# SkillTab-Bench

Review artifact for *SkillTab-Bench: Benchmarking Skill-Driven Agents for Multi-Turn Industrial Table Analysis*. It includes the released skill pool and SkillTab-Eval adapters for Nanobot, Codex, and Claude Code.

**[Open the 134 dialogue records](dataset/tasks.json)** · 560 turns · 2,084 scoring points. The corrected review edition uses 669 original file paths plus one recovered CSV. [Changes and limitations](docs/release-scope.md).

## Quick start

Download this snapshot and use Python 3.11 or newer from its root directory. The offline demonstration and schema check require only the standard library.

```bash
python benchmark.py demo --out runs/demo
python benchmark.py validate --strict --tasks runs/demo/tasks.json
python benchmark.py run-nanobot --tasks runs/demo/tasks.json --data-root demo_data --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config config/nanobot.example.json --prepare-only --k 1 --out runs/nanobot-prep
```

The demonstration uses invented CSVs and checks the scoring and aggregation paths. Its generated `table3.csv` is an example of the output format. The preparation command stages both example tables and the released skill pool without contacting a model provider.

## Run the review tasks

The [task manifest](dataset/tasks.json) is included. Validate it directly. To stage the data, download the original [Source_Data.zip](https://github.com/zzdcn/SkillTab-Bench/blob/f34e6f999beab00c046fa072c41b56732450c793/Source_Data.zip) and the supplemental [metal fabrication CSV](https://github.com/201983290498/TableAgentBench/blob/f70f134f63e4a7b0c4d15b2540953b5e95388586/dataset/tables/chinese_table/金属/金属_金属.csv) using Download raw file, subject to the source terms. Save them as `Source_Data.zip` and `metal.csv` in `assets/`. Do not resave in a spreadsheet editor. The importer verifies SHA-256 digests and checks all table paths. Choose fresh output directories.

```bash
python benchmark.py validate --tasks dataset/tasks.json
python prepare_tasks.py --archive assets/Source_Data.zip --supplement assets/metal.csv --out runs/inputs
python benchmark.py run-nanobot --tasks runs/inputs/case.json --data-root runs/inputs --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config config/nanobot.example.json --prepare-only --k 1 --out runs/cpi-check
```

For all 134 records, replace `runs/inputs/case.json` with `dataset/tasks.json`. The CPI check reads the original CSVs. The scoring tests use controlled inputs. Preparation makes no model calls.

## Review artifact contents

| Item | What this snapshot contains |
| --- | --- |
| Skills | [293 upstream packages](paper-skills/README.md), comprising 93 generic and 200 table-specific skills, with [pinned sources and license notices](paper-skills/manifest.json). |
| Evaluation | Three framework adapters, four skill conditions, seven paper metrics, and paired difficulty-stratified exports. |
| Task and table data | 134 task records, a local loader for external tables, and a separate synthetic demonstration. |
| Results | An offline demonstration and reproducible output schema. Paper result logs, final task labels, and the original judge configuration are separate inputs. |

See [data and release scope](docs/release-scope.md) for the historical snapshot, dataset counts, and requirements for reproducing the paper tables.

## Run the manuscript protocol

1. Supply a frozen, reviewed task file and the permitted source tables. The demo's `runs/demo/tasks.json` provides the annotated schema. Run `python benchmark.py validate --strict --tasks paper-tasks.json`.
2. Use the [released skill pool](paper-skills/README.md) with `--asset-profile paper --skills-root paper-skills`. The loader validates both pool sizes and disallows overlapping package names. Review any task-level skill labels against the released inventory before using skill diagnostics.
3. Run each desired condition: `no-skill`, `generic-only`, `table-only`, `full-skill`. Use the same task file, runtime settings, and `--k 3` for all conditions. For a provider-backed Nanobot run, install a compatible runtime and configure a local copy of `config/nanobot.example.json`. Keep each run in a separate output directory. Table hints are disabled by default.
4. Run the judge and scorer. The example uses an independent, authenticated Codex judge. The rules-only path, obtained by omitting both judge flags, is useful for smoke tests and does not produce RQ.

```bash
python benchmark.py run-nanobot --tasks paper-tasks.json --data-root /path/to/approved-tables --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config local-nanobot.json --k 3 --out runs/nanobot-full
python benchmark.py judge --tasks paper-tasks.json --runs runs/nanobot-full/raw_runs.jsonl --judge-model YOUR_JUDGE_MODEL --judge-logs runs/judge-nanobot-full --telemetry reviewed-telemetry.jsonl --out runs/nanobot-full/graded.jsonl
python benchmark.py score --tasks paper-tasks.json --runs runs/nanobot-full/graded.jsonl --k 3 --out runs/paper-summary
```

Omit `--telemetry` if verified tool events are unavailable. Unavailable metrics are emitted as `N/A` with explicit coverage counts. For a score across conditions, pass all judged JSONL files after `--runs`. A group with missing runs is rejected. Each failure should be recorded, with successfully answered turns preserved.

| Output | Contents |
| --- | --- |
| `table3.csv` | Full Skill rows in manuscript metric order. TC is in thousands of tokens and rates are percentages. |
| `table4.csv` | Avg@k and SC for the four manuscript condition labels. |
| `summary.csv`, `summary.json`, `scores.jsonl` | All conditions, metric coverage, and run or turn detail. Include the five historical skill diagnostics with `--include-skill-diagnostics`. |
| `difficulty.csv` | With `--difficulty-ablation`, paired No Skill / Full Skill scores, deltas and sample counts for both difficulty axes. Requires reviewed annotations and matching conditions. |

The [evaluation protocol](docs/evaluation.md) documents data fields, difficulty rules, judging, logging, token counting, and framework boundaries. See [the migration log](CHANGELOG.md) for release changes and validation scope.

For existing outputs from the upstream Nanobot runner, `python benchmark.py import-nanobot --help` describes their conversion to the common run format. Imported upstream conditions retain their historical provenance.
