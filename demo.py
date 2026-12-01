"""Offline integration fixture using real joins and aggregations on invented CSVs."""
from __future__ import annotations

import csv
import operator
from collections import defaultdict
from pathlib import Path

import benchmark as bench


def fixture():
    return [{
        "task_id": "demo_department_pay", "instruction": "Compare total payouts across departments.",
        "task_type": "comparison", "dag_type": "branch_merge", "provenance": "demo",
        "difficulty_axes": {"task": "medium", "table": "easy"},
        "table_features": {"multi_sheet": False, "complex_header": False},
        "data_assets": [{"path": path, "env_path": path} for path in ("salaries.csv", "bonuses.csv")],
        "required_tables": ["salaries.csv", "bonuses.csv"],
        "skills": ["join-csv", "group-sum", "rank", "check-keys", "round-currency"],
        "skill_plans": [
            {"id": "python", "slots": {"keys": ["check-keys"], "join": ["join-csv", "merge-csv"],
                                       "group": ["group-sum"], "rank": ["rank"], "round": ["round-currency"]},
             "edges": [["join", "group"], ["group", "rank"]], "table_slots": ["join", "group"]},
            {"id": "sql", "slots": {"keys": ["check-keys"], "combine": ["sql-join-aggregate"],
                                    "rank": ["rank"], "round": ["round-currency"]},
             "edges": [["combine", "rank"]], "table_slots": ["combine"]},
        ],
        "subquestions": [
            {"id": "q_keys", "turn": 0, "question": "What is the key?"},
            {"id": "q_coverage", "turn": 0, "question": "Are key counts compatible?"},
            {"id": "q_totals", "turn": 1, "question": "Compare total payouts."},
        ],
        "question_edges": [["q_keys", "q_totals"], ["q_coverage", "q_totals"]],
        "turns": [
            {"idx": 0, "question": "Identify the join key and check how many matched employees there are.",
             "score_points": ["Identify employee_id.", "Report 3 matched employees."]},
            {"idx": 1, "question": "Sum base and bonus payouts by department. Which leads and by how much?",
             "score_points": ["Ops total is 230.", "Sales total is 175.", "Ops leads by 55."]},
        ],
    }]


def solve(workspace, variant):
    sal, bon = "salaries.csv", "bonuses.csv"
    with (workspace / sal).open(newline="", encoding="utf-8") as f:
        salaries = list(csv.DictReader(f))
    with (workspace / bon).open(newline="", encoding="utf-8") as f:
        bonuses = {row["employee_id"]: int(row["bonus"]) for row in csv.DictReader(f)}
    matched = {row["employee_id"] for row in salaries}.intersection(bonuses)
    initial_answer = f"employee_id is the join key. There are {len(matched)} matched employees."
    quality = {"fluency": 1, "logic": 1, "relevance": 1}
    first = {"idx": 0, "answer": initial_answer, "points": [True, len(matched) == 3],
             "rq": quality, "tokens": {"input": 40, "output": 14}}
    if variant == "error":
        return [first], {"loaded": ["join-csv", "rank"], "invoked": ["rank"], "tables": [sal]}, None
    if variant == "sql":
        import sqlite3

        conn = sqlite3.connect(":memory:")
        try:
            conn.executescript("create table sal(id text, dept text, base integer); create table bonus(id text, val integer);")
            conn.executemany("insert into sal values (?, ?, ?)",
                             [(row["employee_id"], row["department"], int(row["base"])) for row in salaries])
            conn.executemany("insert into bonus values (?, ?)", bonuses.items())
            totals = dict(conn.execute("select dept, sum(base+val) from sal join bonus using(id) group by dept"))
        finally:
            conn.close()
        invoked = ["sql-join-aggregate", "round-currency", "check-keys", "rank"]
    else:
        totals = defaultdict(int)
        for row in salaries:
            if row["employee_id"] in matched:
                totals[row["department"]] += int(row["base"]) + bonuses[row["employee_id"]]
        invoked = ["check-keys", "merge-csv", "group-sum", "rank", "round-currency"]
    ranked = sorted(totals.items(), key=operator.itemgetter(1), reverse=True)
    lead = ranked[0][1] - ranked[1][1]
    answer = f"Ops: {totals['Ops']}. Sales: {totals['Sales']}. {ranked[0][0]} leads by {lead}."
    second = {"idx": 1, "answer": answer,
              "points": [totals["Ops"] == 230, totals["Sales"] == 175, ranked[0][0] == "Ops" and lead == 55],
              "rq": quality, "tokens": {"input": 92, "output": 24}}
    return [first, second], {"loaded": sorted(set(invoked)), "invoked": invoked, "tables": [sal, bon]}, quality


def run_demo(out):
    tasks = fixture()
    counts = bench.validate(tasks, strict=True)
    runs = []
    for rep, variant in enumerate(("python", "sql", "error"), 1):
        turns, trace, final = solve(Path(__file__).resolve().parent / "demo_data", variant)
        runs.append({"task_id": tasks[0]["task_id"], "rep": rep, "framework": "offline", "model": "deterministic-fixture",
                     "skill_mode": "full-skill", "protocol": "offline-fixture",
                     "judge": "exact-fixture", "status": "failed" if final is None else "completed",
                     "turns": turns, "trace": trace, "rq_final": final, "error": "simulated failure" if final is None else None})
    bench.write(out / "tasks.json", tasks)
    bench.write_lines(out / "runs.jsonl", runs)
    result_group = bench.score(tasks, runs, 3, out)[0]
    if tuple(result_group["metrics"]) != bench.PAPER_METRICS:
        raise AssertionError("Default report must use the manuscript's metric set")
    with (out / "table3.csv").open(newline="", encoding="utf-8-sig") as handle:
        table = list(csv.reader(handle))
    if len(table) != 2 or table[0][-7:] != [
        "Avg@3 (%)", "RQ (%)", "TC (k)", "SC (%)", "Avg@3-turn (%)", "RQ-turn (%)", "TRR (%)"
    ]:
        raise AssertionError("Paper table column order is incorrect")
    diagnostics = out / "with_skill_diagnostics"
    group = bench.score(tasks, runs, 3, diagnostics, include_skill_diagnostics=True)[0]
    scores = bench.read_lines(diagnostics / "scores.jsonl")
    expected = {"Avg@k": 2 / 3, "RQ": 1, "TC": 170, "SR-F1": (2 + 4 / 7) / 3, "SUR": 5 / 6,
                "SKN": 10 / 3, "SOA": 2 / 3, "SC": 0.8, "Avg@k-turn": 5 / 6, "RQ-turn": 1,
                "TRR": 5 / 6, "TPSR": 5 / 6}
    import math

    for metric, expected_value in expected.items():
        if not math.isclose(group["metrics"][metric], expected_value):
            raise AssertionError(f"{metric}: {group['metrics'][metric]} != {expected_value}")
    if [row["selected_skill_plan"] for row in scores] != ["python", "sql", "python"] or any(
            group["coverage"][metric] != 2 for metric in ("RQ", "TC")):
        raise AssertionError("Alternate plan selection or missing data accounting failed")
    try:
        bench.score(tasks, runs[:-1], 3, out)
    except ValueError as exc:
        if "missing 1 run" not in str(exc):
            raise
    else:
        raise AssertionError("Incomplete repetition grid was accepted")
    # Test a reverse prerequisite and optional invocation without touching input files.
    sample = {**runs[0], "trace": {**runs[0]["trace"], "invoked": ["rank", "group-sum", "merge-csv"]}}
    if bench.score_run(tasks[0], sample)["metrics"]["SOA"] != 0:
        raise AssertionError("Reversed skill edges must fail")
    comparison = [*runs, *[{**row, "skill_mode": "no-skill"} for row in runs]]
    comparison[3] = {**comparison[3], "turns": [runs[0]["turns"][0],
                     {**runs[0]["turns"][1], "points": [True, True, False]}]}
    ablation = out / "difficulty_check"
    bench.score(tasks, comparison, 3, ablation, difficulty_ablation=True)
    with (ablation / "difficulty.csv").open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    task_avg = next(row for row in rows if row["axis"] == "task" and row["difficulty"] == "medium"
                    and row["metric"] == "Avg@k")
    if task_avg["paired_observations"] != "3" or not math.isclose(float(task_avg["full_minus_no_skill"]), 1/3):
        raise AssertionError("Difficulty ablation paired the wrong runs")
    result = {"status": "PASS", **counts, "runs": len(runs), "completed": 2, "injected_failures": 1,
              "paper_metrics_verified": len(bench.PAPER_METRICS),
              "optional_skill_metrics_verified": len(bench.SKILL_DIAGNOSTICS),
              "difficulty_ablation_verified": True,
              "summary": str(out / "summary.csv")}
    bench.write(out / "smoke_result.json", result)
    return result
