"""SkillTab-Bench reproduction CLI. Python 3.11+, standard library."""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import sys
import subprocess
from collections import defaultdict
from pathlib import Path

from legacy.evaluation import evaluate_task_outputs as legacy


ROOT = Path(__file__).resolve().parent
QUALITY = ("fluency", "logic", "relevance")
GROUP = ("framework", "model", "skill_mode", "judge", "protocol")
PAPER_METRICS = ("Avg@k", "RQ", "TC", "SC", "Avg@k-turn", "RQ-turn", "TRR")
SKILL_DIAGNOSTICS = ("SR-F1", "SUR", "SKN", "SOA", "TPSR")
SKILL_MODES = ("no-skill", "generic-only", "table-only", "full-skill")
DAG_TYPES = {"chain", "tree", "branch_merge", "star", "mesh"}
HIGH_COMPLEXITY_DAGS = {"branch_merge", "mesh"}
DIFFICULTY_LEVELS = ("easy", "medium", "hard")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_lines(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def write_lines(path, values):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in values), encoding="utf-8")


def names(value, label, unique=True):
    require(isinstance(value, list) and all(isinstance(x, str) and x.strip() for x in value), label)
    require(not unique or len(set(value)) == len(value), f"{label}: duplicate identifier")
    return set(value)


def dag(nodes, edges, label):
    parents = {node: set() for node in nodes}
    for edge in edges:
        require(isinstance(edge, list) and len(edge) == 2 and all(x in parents for x in edge), f"{label}: bad edge {edge}")
        before, after = edge
        require(before not in parents[after], f"{label}: duplicate edge {edge}")
        parents[after].add(before)
    while parents:
        ready = {node for node, deps in parents.items() if not deps}
        require(ready, f"{label}: dependency cycle")
        parents = {node: deps - ready for node, deps in parents.items() if node not in ready}


def difficulty_levels(task):
    if "annotation" not in task:
        return task.get("difficulty_axes")
    label = task["annotation"]
    tid = task["task_id"]
    require(isinstance(label, dict), f"{tid}: invalid annotation")
    dag_type = label.get("dag_type")
    require(dag_type in ("Chain", "Tree", "Branch-Merge", "Star", "Mesh"), f"{tid}: DAG type")
    normalized = dag_type.lower().replace("-", "_")
    require(task.get("dag_type", normalized) == normalized, f"{tid}: conflicting DAG types")
    require(label.get("group") in ("Human-written", "LLM-assisted"), f"{tid}: group")
    expected = DIFFICULTY_LEVELS[int(len(task["turns"]) > 4) + int(normalized in HIGH_COMPLEXITY_DAGS)]
    require(label.get("task_difficulty") == expected.title(), f"{tid}: task difficulty")
    table = label.get("table_difficulty")
    require(table in ("Easy", "Medium", "Hard"), f"{tid}: table difficulty")
    levels = {"task": expected, "table": table.lower()}
    require(task.get("difficulty_axes", levels) == levels, f"{tid}: conflicting difficulty axes")
    return levels


def validate(tasks, strict=False):
    require(isinstance(tasks, list) and tasks, "Expected a nonempty task list")
    ids = names([task["task_id"] for task in tasks], "task IDs")
    turns_total = points_total = subquestions = empty_questions = 0
    source_tables = set()
    for task in tasks:
        tid = task["task_id"]
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", tid), f"{tid}: unsafe task ID")
        require(isinstance(task.get("instruction"), str) and task["instruction"].strip(), f"{tid}: instruction")
        turns = task["turns"]
        assets = task.get("data_assets", [])
        names([asset["env_path"] for asset in assets], f"{tid}: duplicate or invalid workspace table")
        source_tables.update(asset["path"] for asset in assets)
        indices = [turn["idx"] for turn in turns]
        require(indices and indices[0] in ({0} if strict else {0, 1}) and indices == list(range(indices[0], indices[0] + len(turns))), f"{tid}: turns must be contiguous")
        if strict:
            require(2 <= len(turns) <= 6, f"{tid}: expected 2–6 turns")
        for turn in turns:
            require(isinstance(turn.get("question"), str) and (turn["question"].strip() or not strict), f"{tid}: question")
            empty_questions += not turn["question"].strip()
            points = turn["score_points"]
            require(isinstance(points, list) and points and all(isinstance(p, str) and p.strip() for p in points),
                    f"{tid}: scoring points")
            points_total += len(points)
        turns_total += len(turns)
        if "required_tables" in task:
            tables = names(task["required_tables"], f"{tid}: required tables")
            declared = {asset["env_path"] for asset in assets}
            require(tables <= declared, f"{tid}: required tables must match declared env_path")
        if "skill_plans" in task:
            plans = task["skill_plans"]
            require(isinstance(plans, list) and plans, f"{tid}: expected at least one skill plan")
            names([plan["id"] for plan in plans], f"{tid}: skill plan IDs")
            for plan in plans:
                slots = plan["slots"]
                seen = set()
                for slot, aliases in slots.items():
                    choices = names(aliases, f"{tid}: skill slot {slot}")
                    require(choices and not choices.intersection(seen), f"{tid}: overlapping or empty aliases")
                    seen.update(choices)
                names(plan.get("table_slots", []), f"{tid}: table_slots")
                require(set(plan.get("table_slots", [])) <= slots.keys(), f"{tid}: bad table slot")
                dag(slots, plan.get("edges", []), f"{tid}/{plan['id']}")
        if strict:
            difficulty_levels(task)
            if "provenance" in task:
                require(task["provenance"] in {"synthetic_reviewed", "expert_written", "demo"}, f"{tid}: provenance")
            if "task_type" in task:
                require(task["task_type"] in {"comparison", "trend", "distribution", "anomaly", "correlation"},
                        f"{tid}: task type")
            if "dag_type" in task:
                require(task["dag_type"] in DAG_TYPES, f"{tid}: DAG type (use branch_merge for Branch-Merge)")
            if "table_features" in task:
                features = task["table_features"]
                require(isinstance(features, dict) and set(features) == {"multi_sheet", "complex_header"}
                        and all(type(flag) is bool for flag in features.values()), f"{tid}: table features")
            if "difficulty_axes" in task:
                require("dag_type" in task and "table_features" in task,
                        f"{tid}: difficulty_axes needs dag_type and table_features")
                expected = {
                    "task": DIFFICULTY_LEVELS[int(len(turns) > 4) + int(task["dag_type"] in HIGH_COMPLEXITY_DAGS)],
                    "table": DIFFICULTY_LEVELS[sum(task["table_features"].values())],
                }
                require(task["difficulty_axes"] == expected, f"{tid}: difficulty axes must match {expected}")
            if "required_tables" in task:
                require(task["required_tables"], f"{tid}: required tables must be nonempty")
            require("question_edges" not in task or "subquestions" in task, f"{tid}: edges need subquestions")
            workspace = {asset["env_path"] for asset in assets}
            for turn in turns:
                if "related_tables" in turn:
                    refs = names(turn["related_tables"], f"{tid}: related tables", unique=False)
                    require(refs and refs <= workspace, f"{tid}: invalid related tables")
        if "subquestions" in task:
            nodes = task["subquestions"]
            node_ids = names([node["id"] for node in nodes], f"{tid}: question nodes")
            for node in nodes:
                require(node["turn"] in indices and node.get("question", "").strip(), f"{tid}: invalid question node")
            dag(node_ids, task.get("question_edges", []), f"{tid}: question DAG")
            by_node = {node["id"]: node["turn"] for node in nodes}
            require(all(by_node[a] <= by_node[b] for a, b in task.get("question_edges", [])),
                    f"{tid}: prerequisite occurs after dependent turn")
            if strict:
                require(set(by_node.values()) == set(indices), f"{tid}: every turn needs a subquestion")
            subquestions += len(nodes)
    return {"tasks_or_dialogues": len(ids), "turns": turns_total, "score_points": points_total,
            "unique_source_tables": len(source_tables),
            "annotated_subquestions": subquestions if any("subquestions" in task for task in tasks) else None,
            "empty_questions": empty_questions,
            "tasks_with_subquestions": sum("subquestions" in task for task in tasks),
            "tasks_with_required_tables": sum(bool(task.get("required_tables")) for task in tasks)}


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def average(values):
    present = [value for value in values if value is not None]
    return statistics.fmean(present) if present else None


def rq(value, label):
    if value is None:
        return None
    require(isinstance(value, dict) and set(value) == set(QUALITY), f"{label}: expected fluency, logic, relevance")
    for score in value.values():
        require(type(score) in (int, float) and math.isfinite(score) and 0 <= score <= 1,
                f"{label}: response quality outside [0,1]")
    return average(value.values())


def process_metrics(task, trace):
    loaded = trace.get("loaded")
    invoked = trace.get("invoked")
    tables = trace.get("tables")
    if loaded is not None:
        loaded = names(loaded, "loaded skills")
    if invoked is not None:
        names(invoked, "invoked skills", unique=False)
    if tables is not None:
        tables = names(tables, "retrieved tables")
    required = task.get("required_tables")
    results = {
        "SUR": ratio(len(loaded.intersection(invoked)), len(loaded)) if loaded is not None and invoked is not None else None,
        "SKN": len(invoked) if invoked is not None else None,
        "TRR": ratio(len(set(required).intersection(tables)), len(required))
        if required is not None and tables is not None else None,
        "SR-F1": None, "SOA": None, "TPSR": None,
    }
    best_id = None
    plans = task.get("skill_plans")
    if plans and (loaded is not None or invoked is not None):
        candidates = []
        for plan in plans:
            slots = {slot: set(aliases) for slot, aliases in plan["slots"].items()}
            slots_loaded = {slot for slot in slots if loaded is not None and slots[slot] & loaded}
            # At most one acceptable alias receives credit per capability, including for precision.
            matched = len(slots_loaded)
            f1 = (ratio(2 * matched, len(loaded) + len(slots)) if loaded is not None else None)
            positions = {}
            if invoked is not None:
                for index, skill in enumerate(invoked):
                    for slot, aliases in slots.items():
                        if skill in aliases:
                            positions.setdefault(slot, index)
            edges = plan.get("edges", [])
            soa = (ratio(sum(a in positions and b in positions and positions[a] < positions[b] for a, b in edges),
                         len(edges)) if invoked is not None else None)
            table_slots = set(plan.get("table_slots", []))
            tpsr = ratio(len(table_slots & slots_loaded), len(table_slots)) if loaded is not None else None
            candidates.append(((f1 if f1 is not None else -1, len(positions), soa if soa is not None else -1),
                               plan["id"], f1, soa, tpsr))
        _, best_id, f1, soa, tpsr = min(candidates, key=lambda row: (tuple(-v for v in row[0]), row[1]))
        results.update({"SR-F1": f1, "SOA": soa, "TPSR": tpsr})
    return results, best_id


def score_run(task, row):
    trace = row.get("trace") or {}
    observed, plan_id = process_metrics(task, trace)
    require(row.get("status") in {"completed", "failed"}, "status must be completed or failed")
    turns = task["turns"]
    records = {turn["idx"]: turn for turn in row["turns"]}
    require(len(records) == len(row["turns"]) and records.keys() <= {turn["idx"] for turn in turns},
            f"{task['task_id']}: unexpected or duplicate turn index")
    if row["status"] == "completed":
        require(len(records) == len(turns), f"{task['task_id']}: completed run is missing turns")
    point_values = []
    turn_rows = []
    tokens = []
    for turn in turns:
        idx = turn["idx"]
        observed_turn = records.get(idx, {})
        answer = observed_turn.get("answer", "")
        require(isinstance(answer, str), "answer must be a string")
        points = observed_turn.get("points")
        if not answer.strip() and row["status"] == "failed" and points is None:
            points = [False] * len(turn["score_points"])
        require(isinstance(points, list) and len(points) == len(turn["score_points"])
                and all(type(point) is bool for point in points),
                f"{task['task_id']} turn {idx}: expected one Boolean verdict per scoring point")
        require(answer.strip() or not any(points), f"{task['task_id']} turn {idx}: empty response cannot pass")
        point_values.extend(points)
        turn_rows.append({"idx": idx, "correct": int(bool(answer.strip()) and all(points)),
                          "SC": average(points), "RQ-turn": rq(observed_turn.get("rq"), f"turn {idx}")})
        counts = observed_turn.get("tokens")
        if counts is not None:
            require(set(counts) == {"input", "output"} and all(type(x) is int and x >= 0 for x in counts.values()),
                    "tokens must be non-negative integer input and output counts")
            tokens.append(sum(counts.values()))
    observed.update({
        "Avg@k": int(row["status"] == "completed" and all(turn["correct"] for turn in turn_rows)),
        "RQ": rq(row.get("rq_final"), "final answer"), "TC": sum(tokens) if len(tokens) == len(turns) else None,
        "SC": average(point_values), "Avg@k-turn": average(turn["correct"] for turn in turn_rows),
        "RQ-turn": average(turn["RQ-turn"] for turn in turn_rows),
    })
    return {"task_id": task["task_id"], "rep": row["rep"], "status": row["status"],
            "selected_skill_plan": plan_id, "metrics": observed, "turns": turn_rows}


def score(tasks, runs, k, out, repeat_count=None, avg_reps=None,
          include_skill_diagnostics=False, difficulty_ablation=False):
    require(type(k) is int and k > 0, "k must be a positive integer")
    repeat_count = k if repeat_count is None else repeat_count
    avg_reps = list(range(1, k + 1)) if avg_reps is None else avg_reps
    require(repeat_count >= k and len(avg_reps) == k and len(set(avg_reps)) == k
            and all(1 <= rep <= repeat_count for rep in avg_reps), "Invalid Avg@k repetition selection")
    task_index = {task["task_id"]: task for task in tasks}
    if difficulty_ablation:
        validate(tasks, strict=True)
        require(all(difficulty_levels(task) is not None for task in tasks),
                "Difficulty ablation requires annotation or difficulty_axes for every task.")
    grouped = defaultdict(dict)
    require(runs, "No run records")
    for row in runs:
        tid, rep = row["task_id"], row["rep"]
        group = tuple(row.get("protocol", "default") if field == "protocol" else row[field] for field in GROUP)
        require(all(isinstance(x, str) and x.strip() for x in group), "Empty experimental condition")
        require(tid in task_index and type(rep) is int and 1 <= rep <= repeat_count, f"Invalid task or repetition: {tid}/{rep}")
        key = (tid, rep)
        require(key not in grouped[group], f"Duplicate run: {group} {key}")
        grouped[group][key] = score_run(task_index[tid], row)
    if difficulty_ablation:
        require(any((framework, model, "full-skill", judge, protocol) in grouped
                    for framework, model, mode, judge, protocol in grouped if mode == "no-skill"),
                "Difficulty ablation requires matched No Skill and Full Skill conditions")
    expected = {(tid, rep) for tid in task_index for rep in range(1, repeat_count + 1)}
    runs_scored = []
    summary = []
    metrics = PAPER_METRICS + (SKILL_DIAGNOSTICS if include_skill_diagnostics else ())
    for group, records in sorted(grouped.items()):
        missing = sorted(expected - records.keys())
        require(not missing, f"{group}: missing {len(missing)} run(s), first {missing[:5]}")
        condition = dict(zip(GROUP, group))
        rows = []
        for key in sorted(expected):
            row = records[key]
            eligible = row["rep"] in avg_reps
            row["metrics"] = {metric: row["metrics"][metric] for metric in metrics}
            if not include_skill_diagnostics:
                row.pop("selected_skill_plan")
            rows.append({metric: (value if eligible or metric not in ("Avg@k", "Avg@k-turn") else None)
                         for metric, value in row["metrics"].items()})
            runs_scored.append({**condition, "included_in_avg_at_k": eligible, **row})
        summary.append({**condition, "tasks": len(tasks), "k": k, "repeat_count": repeat_count, "runs": len(rows),
                        "failed_runs": sum(record["status"] == "failed" for record in records.values()),
                        "metrics": {metric: average(row[metric] for row in rows) for metric in metrics},
                        "coverage": {metric: sum(row[metric] is not None for row in rows) for metric in metrics}})
    out.mkdir(parents=True, exist_ok=True)
    write(out / "summary.json", {"avg_reps": avg_reps, "groups": summary})
    write_lines(out / "scores.jsonl", runs_scored)
    with (out / "summary.csv").open("w", newline="", encoding="utf-8-sig") as f:
        columns = [*GROUP, "tasks", "k", "repeat_count", "runs", "failed_runs"]
        writer = csv.DictWriter(f, columns + list(metrics) + [f"{m}_n" for m in metrics])
        writer.writeheader()
        for group in summary:
            writer.writerow({**{key: group[key] for key in columns}, **group["metrics"],
                             **{f"{metric}_n": n for metric, n in group["coverage"].items()}})
    write_paper_table(out / "table3.csv", PAPER_METRICS, k,
                      (group for group in summary if group["skill_mode"] == "full-skill"))
    write_paper_table(out / "table4.csv", ("Avg@k", "SC"), k,
                      (group for group in summary if group["skill_mode"] in SKILL_MODES))
    if difficulty_ablation:
        write_difficulty_ablation(out / "difficulty.csv", tasks, runs_scored)
    return summary


def write_paper_table(path, metrics, k, groups):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        headings = ["TC (k)" if metric == "TC" else f"{metric.replace('@k', '@' + str(k))} (%)"
                    for metric in metrics]
        writer.writerow([*GROUP, *headings])
        for group in groups:
            values = []
            for metric in metrics:
                value = group["metrics"][metric]
                scale = 0.001 if metric == "TC" else 100
                values.append("N/A" if value is None else f"{value * scale:.2f}")
            writer.writerow([*(group[key] for key in GROUP), *values])


def write_difficulty_ablation(path, tasks, scores):
    match_fields = ("framework", "model", "judge", "protocol")
    by_condition = defaultdict(lambda: defaultdict(dict))
    for row in scores:
        mode = row["skill_mode"]
        if mode in {"no-skill", "full-skill"}:
            group = tuple(row[field] for field in match_fields)
            by_condition[group][mode][(row["task_id"], row["rep"])] = row
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow([*match_fields, "axis", "difficulty", "dialogues", "run_pairs", "metric",
                         "paired_observations", "no_skill", "full_skill", "full_minus_no_skill"])
        for group, conditions in sorted(by_condition.items()):
            if set(conditions) != {"no-skill", "full-skill"}:
                continue
            no_skill = conditions["no-skill"]
            full_skill = conditions["full-skill"]
            for axis, metrics in (("task", ("Avg@k", "TC")), ("table", ("Avg@k", "TRR", "TC"))):
                for level in DIFFICULTY_LEVELS:
                    task_ids = {task["task_id"] for task in tasks if difficulty_levels(task)[axis] == level}
                    keys = sorted(key for key in no_skill if key[0] in task_ids)
                    for metric in metrics:
                        pairs = [(no_skill[key]["metrics"][metric], full_skill[key]["metrics"][metric])
                                 for key in keys if metric != "Avg@k" or no_skill[key]["included_in_avg_at_k"]]
                        observed = [(a, b) for a, b in pairs if a is not None and b is not None]
                        writer.writerow([
                            *group, axis, level, len(task_ids), len(pairs), metric, len(observed),
                            average(a for a, _ in observed), average(b for _, b in observed),
                            average(b - a for a, b in observed),
                        ])


def import_legacy(tasks, roots, model, output, judge, annotations=None):
    index = {task["task_id"]: task for task in tasks}
    require(len(set(roots)) == len(roots), "Duplicate --run-root")
    found = sorted({root for path in roots for root in legacy.discover_run_roots_from_path(path.resolve())})
    require(found, "No upstream run directories found")
    metadata = read_lines(annotations) if annotations else []
    traces = {(row["task_id"], row["skill_mode"], row["run_id"]): row for row in metadata}
    require(len(traces) == len(metadata), "Duplicate legacy trace record")
    rows = []
    for root in found:
        manifest = legacy.read_run_metadata(root)
        tid = manifest.get("task_id") or legacy.infer_task_id_from_run_root(root, index)
        require(tid in index, f"No matching task for {root}")
        mode = manifest.get("skill_mode") or legacy.infer_skill_mode_from_run_root(root)
        require(mode in {"on", "off"}, f"No upstream skill mode for {root}")
        run_id = manifest.get("run_id") or root.name
        suffix = re.search(r"_rep(\d+)$", run_id)
        rep = int(suffix.group(1)) if suffix else 1
        result_path = root / "task_result.json"
        require(result_path.is_file(), f"Missing task_result.json for {root}")
        raw = read(result_path)
        require(raw["status"] in {"completed", "failed"}, f"Unexpected status in {result_path}")
        answers = {turn["idx"]: turn["content"] for turn in raw["turns"]
                   if turn.get("returncode") == 0 and isinstance(turn.get("content"), str)}
        if judge == "raw":
            evaluated = {"turns": index[tid]["turns"]}
        elif judge == "rule":
            evaluated = legacy.evaluate(index[tid], answers)
        else:
            evaluated = read(root / "evaluation_result.json")
            require(evaluated.get("judge") == "llm" and evaluated.get("task_id") == tid and evaluated.get("judge_model"),
                    f"Expected an LLM evaluation_result.json for {root}")
        judge_id = None if judge == "raw" else "legacy-rule" if judge == "rule" else f"legacy-llm/{evaluated['judge_model']}"
        extra = traces.pop((tid, mode, run_id), {})
        by_turn = {turn["idx"]: turn for turn in extra.get("turns", [])}
        require(len(by_turn) == len(extra.get("turns", []))
                and by_turn.keys() <= {turn["idx"] for turn in index[tid]["turns"]},
                f"Extra telemetry has unexpected or duplicate turn indices for {root}")
        records = []
        for turn in evaluated["turns"]:
            idx = turn["idx"]
            answer = answers.get(idx, "")
            if judge == "llm" and idx in answers:
                require(turn.get("model_output") == answer, f"Stale judge answer in {root}, turn {idx}")
                require(not any(str(point.get("note", "")).startswith("rule_fallback") for point in turn["points"]),
                        f"Mixed rule fallback and LLM scores in {root}, turn {idx}")
            points = {} if judge == "raw" else {
                "points": [bool(point["passed"]) if answer.strip() else False for point in turn["points"]]}
            records.append({"idx": idx, "answer": answer, **points,
                            **{key: by_turn[idx][key] for key in ("rq", "tokens") if key in by_turn.get(idx, {})}})
        rows.append({"task_id": tid, "rep": rep, "framework": "nanobot", "model": model, "skill_mode": mode,
                     "judge": judge_id, "status": raw["status"], "turns": records, "trace": extra.get("trace"),
                     "rq_final": extra.get("rq_final"), "source_run": str(root),
                     "protocol": f"legacy-upstream/hints/{raw.get('skill_policy', 'available')}"})
    require(not traces, f"Telemetry records unmatched to runs: {list(traces)[:5]}")
    write_lines(output, rows)
    return len(rows)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate_cmd = commands.add_parser("validate", help="Check task definitions and count tasks, turns and points")
    validate_cmd.add_argument("--tasks", type=Path, required=True)
    validate_cmd.add_argument("--strict", action="store_true")
    score_cmd = commands.add_parser("score", help="Compute manuscript metrics from judged traces")
    score_cmd.add_argument("--tasks", type=Path, required=True)
    score_cmd.add_argument("--runs", type=Path, nargs="+", required=True)
    score_cmd.add_argument("--k", type=int, default=3)
    score_cmd.add_argument("--repeat-count", type=int)
    score_cmd.add_argument("--avg-reps", type=int, nargs="+")
    score_cmd.add_argument("--include-skill-diagnostics", action="store_true",
                           help="Add five historical process metrics to audit output")
    score_cmd.add_argument("--difficulty-ablation", action="store_true",
                           help="Export matched No Skill and Full Skill scores by reviewed difficulty")
    score_cmd.add_argument("--out", type=Path, required=True)
    import_cmd = commands.add_parser("import-nanobot", help="Normalize judged public Nanobot runs")
    import_cmd.add_argument("--tasks", type=Path, required=True)
    import_cmd.add_argument("--run-root", type=Path, action="append", required=True)
    import_cmd.add_argument("--model", required=True)
    import_cmd.add_argument("--judge", choices=("rule", "llm", "raw"), default="rule")
    import_cmd.add_argument("--telemetry", type=Path)
    import_cmd.add_argument("--out", type=Path, required=True)
    demo_cmd = commands.add_parser("demo", help="Run a deterministic, offline smoke test")
    demo_cmd.add_argument("--out", type=Path, required=True)
    for name in ("run-codex", "run-claude", "run-nanobot"):
        runner = commands.add_parser(name, help="Execute multi-turn tasks through this agent CLI")
        runner.add_argument("--tasks", type=Path, required=True)
        runner.add_argument("--data-root", type=Path, required=True)
        runner.add_argument("--skills-root", type=Path, help="Parent of per-category skill directories")
        runner.add_argument("--asset-profile", choices=("paper", "upstream"), default="paper",
                            help="Use the released paper inventory or a separately supplied legacy inventory")
        runner.add_argument("--skill-mode", choices=SKILL_MODES, default="no-skill")
        runner.add_argument("--table-hints", action="store_true")
        runner.add_argument("--k", type=int, default=3)
        if name == "run-nanobot":
            runner.add_argument("--config", type=Path, required=True)
            runner.add_argument("--max-tool-iterations", type=int, default=70)
            runner.add_argument("--prepare-only", action="store_true")
        else:
            runner.add_argument("--model", required=True)
            runner.add_argument("--bin")
        runner.add_argument("--timeout", type=int, default=600)
        runner.add_argument("--out", type=Path, required=True)
    judge_cmd = commands.add_parser("judge", help="Judge raw runs with a rule or independent Codex session")
    judge_cmd.add_argument("--tasks", type=Path, required=True)
    judge_cmd.add_argument("--runs", type=Path, required=True)
    judge_cmd.add_argument("--out", type=Path, required=True)
    judge_cmd.add_argument("--judge-model")
    judge_cmd.add_argument("--judge-logs", type=Path)
    judge_cmd.add_argument("--telemetry", type=Path, help="Reviewed trace annotations keyed by experimental cell")
    judge_cmd.add_argument("--bin", default="codex")
    judge_cmd.add_argument("--timeout", type=int, default=300)
    subset_cmd = commands.add_parser("subset", help="Export a fixed task subset for a pilot or final split")
    subset_cmd.add_argument("--tasks", type=Path, required=True)
    subset_cmd.add_argument("--task-id", required=True, nargs="+")
    subset_cmd.add_argument("--out", type=Path, required=True)
    return parser


def main():
    args = build_parser().parse_args()
    if args.command == "demo":
        from demo import run_demo
        result = run_demo(args.out)
    else:
        tasks = read(args.tasks)
        counts = validate(tasks, getattr(args, "strict", False))
        if args.command == "validate":
            result = counts
        elif args.command == "score":
            groups = score(tasks, [row for path in args.runs for row in read_lines(path)], args.k, args.out,
                           args.repeat_count, args.avg_reps, args.include_skill_diagnostics,
                           args.difficulty_ablation)
            result = {"groups": len(groups), "summary": str(args.out / "summary.csv")}
        elif args.command == "subset":
            selected_ids = names(args.task_id, "subset IDs")
            selected = [task for task in tasks if task["task_id"] in selected_ids]
            require(len(selected) == len(selected_ids), "Unknown task ID")
            write(args.out, selected)
            result = validate(selected)
        elif args.command == "run-nanobot":
            from nanobot_bridge import run_nanobot
            result = run_nanobot(tasks, args)
        elif args.command in ("run-codex", "run-claude"):
            from execution import run_agent
            result = run_agent(tasks, args)
        elif args.command == "judge":
            from execution import judge_runs
            result = judge_runs(tasks, args)
        else:
            result = {"runs_imported": import_legacy(tasks, args.run_root, args.model, args.out,
                                                     args.judge, args.telemetry)}
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
