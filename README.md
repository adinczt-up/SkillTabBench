# SkillTab-Bench

[中文说明](README.zh-CN.md)

SkillTab-Bench evaluates how agents retrieve tables, use skills and analyze data across multiple dialogue turns.

| Resource | Contents |
| --- | --- |
| [Tasks](dataset/tasks.json) | 134 dialogues with 560 turns and per-turn scoring criteria |
| [Tables](dataset/Source_Data.zip) | 669 Excel and CSV files |
| [Skills](paper-skills/) | 93 generic and 200 table-specific skills |
| [Evaluation](benchmark.py) | Nanobot, Codex and Claude Code |

## Quick start

Use Python 3.11 or later. From the repository root, prepare the data, validate the tasks and stage an example workspace offline. Choose a new output directory for each run.

```bash
python prepare_tasks.py --out runs/inputs
python benchmark.py validate --strict --tasks runs/inputs/tasks.json
python benchmark.py run-nanobot --tasks runs/inputs/case.json --data-root runs/inputs --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config config/nanobot.example.json --prepare-only --k 1 --out runs/cpi-check
```

## Run an evaluation

Install Nanobot and create `local-nanobot.json` from the [example configuration](config/nanobot.example.json). Configure the Codex judge and replace `YOUR_JUDGE_MODEL` with its model ID.

```bash
python benchmark.py run-nanobot --tasks runs/inputs/tasks.json --data-root runs/inputs --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config local-nanobot.json --k 3 --out runs/nanobot-full
python benchmark.py judge --tasks runs/inputs/tasks.json --runs runs/nanobot-full/raw_runs.jsonl --judge-model YOUR_JUDGE_MODEL --judge-logs runs/judge-nanobot-full --out runs/nanobot-full/graded.jsonl
python benchmark.py score --tasks runs/inputs/tasks.json --runs runs/nanobot-full/graded.jsonl --k 3 --out runs/paper-summary
```

Set `--skill-mode` to `no-skill`, `generic-only`, `table-only` or `full-skill`. For other frameworks, run `python benchmark.py run-codex --help` or `python benchmark.py run-claude --help`.
