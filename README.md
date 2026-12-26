# SkillTab-Bench

[中文说明](README.zh-CN.md) · [Tasks](dataset/tasks.json) · [Data sources and scope](docs/release-scope.md) · [Evaluation protocol](docs/evaluation.md)

SkillTab-Bench evaluates how agents find relevant tables, use skills and carry information across turns in industrial analysis tasks. The repository contains the task definitions, table files, skill packages and evaluation code for Nanobot, Codex and Claude Code.

| Resource | Contents |
| --- | --- |
| [Task manifest](dataset/tasks.json) | 134 dialogue records and 560 turns, with scoring criteria for each turn. |
| [Source tables](dataset/) | The archive contains 669 distinct files. The default tasks use 546 of them, with 123 in reserve. Counting shared files once per task gives 669 assignments across 134 tasks, or 4.99 files per task. |
| [Skill pool](paper-skills/README.md) | 93 generic and 200 table-specific skills. Agents choose skills from the available pool. |

## Offline quick start

Use Python 3.11 or newer from the repository root. These commands use only the standard library and require no network or credentials. Choose a new output directory for each run.

```bash
python prepare_tasks.py --out runs/inputs
python benchmark.py validate --tasks runs/inputs/tasks.json
python benchmark.py run-nanobot --tasks runs/inputs/case.json --data-root runs/inputs --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config config/nanobot.example.json --prepare-only --k 1 --out runs/cpi-check
```

The first command verifies the SHA-256 digest of the table archive, extracts the 546 assigned files and generates the local scoring manifest. The four-turn CPI case covers Japan, the euro area and the United States. The preparation check stages files and skills without calling a model. See `runs/inputs/verification.json` for counts and arithmetic checks. To test the scorer on synthetic inputs, run `python benchmark.py demo --out runs/demo`.

## Model evaluation

Install a compatible Nanobot runtime. Configure a private `local-nanobot.json` using [the example](config/nanobot.example.json). Use an isolated workspace. Keep credentials and logs out of version control. The example below uses a configured Codex judge. Replace `YOUR_JUDGE_MODEL` with its model ID. Omit `--telemetry reviewed-telemetry.jsonl` if verified tool events are unavailable.

```bash
python benchmark.py run-nanobot --tasks runs/inputs/tasks.json --data-root runs/inputs --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config local-nanobot.json --k 3 --out runs/nanobot-full
python benchmark.py judge --tasks runs/inputs/tasks.json --runs runs/nanobot-full/raw_runs.jsonl --judge-model YOUR_JUDGE_MODEL --judge-logs runs/judge-nanobot-full --telemetry reviewed-telemetry.jsonl --out runs/nanobot-full/graded.jsonl
python benchmark.py score --tasks runs/inputs/tasks.json --runs runs/nanobot-full/graded.jsonl --k 3 --out runs/paper-summary
```

Use `no-skill`, `generic-only`, `table-only` and `full-skill` for pools of 0, 93, 200 and 293 skills. Keep tasks, model settings and repetition counts fixed across conditions. Use separate output paths. Leave table hints off. For other adapters, see `python benchmark.py run-codex --help` and `python benchmark.py run-claude --help`.

## Interpreting results

The seven metrics are Avg@k, RQ, TC, SC, RQ-turn, Avg@k-turn and TRR. See `summary.csv` for coverage and `scores.jsonl` for individual runs. Missing observations are reported as N/A.

TRR measures the fraction of referenced files successfully read in the execution trace. The reference set combines file references across all turns. Multiple sheets in a workbook count as one file.

[Task annotations](dataset/annotations.json) join on `task_id` and appear in each task’s `annotation` field. They cover DAG type, task difficulty, table difficulty and authoring group. Use `--difficulty-ablation` to compare matched `no-skill` and `full-skill` runs.

See the [source notices](docs/release-scope.md), [repository license](LICENSE) and [skill licenses](paper-skills/licenses). Source data may contain contact information. Limit processing to the evaluation and avoid including personal details in outputs.
