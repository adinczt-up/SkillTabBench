"""Run Nanobot with the same benchmark-visible prompts and skill catalog as the other adapters."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import benchmark as bench
from execution import prompt_for, select_skills, stage_skills
from legacy.evaluation import run_isolated_task as upstream


def run_nanobot(tasks, args):
    bench.require(args.k > 0 and args.timeout > 0 and args.max_tool_iterations > 0,
                  "k, timeout and maximum tool iterations must be positive")
    if not args.prepare_only and importlib.util.find_spec("nanobot") is None:
        raise RuntimeError("Nanobot unavailable in this Python environment; install the upstream-compatible runtime")
    skill_mode, protocol, skill_folders = select_skills(args)
    config = upstream.load_base_config(args.config.resolve())
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=False)
    upstream.RUNS_ROOT = root / "native"
    private_skill_root = root / "disabled_native_skill_source"
    private_skill_root.mkdir()
    defaults = config.setdefault("agents", {}).setdefault("defaults", {})
    defaults.update({"contextWindowTokens": 32000, "temperature": 0})
    model = defaults.get("model")
    bench.require(isinstance(model, str) and model.strip(), "Configure the Nanobot model in agents.defaults.model")
    bench.write(root / "conditions.json", {"framework": "nanobot", "model": model, "skill_mode": skill_mode,
                                           "asset_profile": args.asset_profile, "skill_count": len(skill_folders),
                                           "k": args.k, "protocol": protocol, "timeout_s": args.timeout,
                                           "context_window_tokens": 32000, "temperature": 0,
                                           "max_tool_iterations": args.max_tool_iterations,
                                           "tasks": [task["task_id"] for task in tasks]})
    failed = prepared = 0
    raw_path = root / "raw_runs.jsonl"
    with raw_path.open("x", encoding="utf-8") as output:
        for task in tasks:
            for rep in range(1, args.k + 1):
                tid = task["task_id"]
                manifest = upstream.prepare_run(task=task, skill_mode="off", skill_policy="available",
                                                run_id=f"rep{rep:02d}", base_config=config,
                                                timezone="Asia/Shanghai", max_tool_iterations=args.max_tool_iterations,
                                                data_root=args.data_root.resolve(), skills_root=private_skill_root,
                                                extra_skill_paths=[], extra_skill_scope="on",
                                                file_reader_skill=False, overwrite=False)
                run_root = Path(manifest["run_root"])
                workspace = Path(manifest["workspace"])
                stage_skills(skill_folders, workspace)
                for turn in task["turns"]:
                    idx = turn["idx"]
                    (run_root / "prompts" / f"turn_{idx:02d}.txt").write_text(
                        prompt_for(task, turn, bool(skill_folders), args), encoding="utf-8")
                prepared += 1
                if args.prepare_only:
                    continue
                cmd = [sys.executable, str(bench.ROOT / "legacy/evaluation/run_isolated_task.py"),
                       "--task-json", str(args.tasks.resolve()), "--execute-manifest",
                       str(run_root / "manifest.json"), "--backend", "direct", "--turn-timeout", str(args.timeout)]
                with (run_root / "process.log").open("w", encoding="utf-8") as log:
                    try:
                        result = subprocess.run(cmd, cwd=workspace, stdout=log, stderr=subprocess.STDOUT,
                                                timeout=args.timeout * len(task["turns"]) + 60, check=False)
                        exit_code = result.returncode
                    except subprocess.TimeoutExpired:
                        log.write("\nNanobot process exceeded the total repetition timeout.\n")
                        exit_code = 1
                result_path = run_root / "task_result.json"
                recorded = bench.read(result_path) if result_path.is_file() else {}
                turns = [{"idx": turn["idx"], "answer": turn["content"], "tokens": turn.get("tokens")}
                         for turn in recorded.get("turns", [])
                         if turn.get("returncode") == 0 and isinstance(turn.get("content"), str)]
                success = (exit_code == 0 and recorded.get("status") == "completed" and len(turns) == len(task["turns"])
                           and all(turn["answer"].strip() for turn in turns))
                failed += not success
                row = {"task_id": tid, "rep": rep, "framework": "nanobot", "model": model, "skill_mode": skill_mode,
                       "protocol": protocol, "status": "completed" if success else "failed", "turns": turns,
                       "error": None if success else f"See {run_root / 'process.log'}", "source_run": str(run_root)}
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
                output.flush()
    return {"prepared_runs": prepared, "prepare_only": args.prepare_only,
            "raw_runs": None if args.prepare_only else str(raw_path), "failed_runs": failed}
