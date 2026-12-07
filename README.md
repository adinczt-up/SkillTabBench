# SkillTab-Bench

Companion repository for *SkillTab-Bench: Benchmarking Skill-Driven Agents for Multi-Turn Industrial Table Analysis*. It contains the public benchmark snapshot and SkillTab-Eval adapters for Nanobot, Codex, and Claude Code.

## Quick start

Download or check out this repository, then open its root directory. Use Python 3.11 or newer. The offline demo, archive preparation, validation, and aggregation require only the standard library.

```bash
python benchmark.py demo --out runs/demo
python benchmark.py validate --tasks legacy/task.json
python benchmark.py prepare-resources --out assets
```

The demo solves a small two-turn task using both Python and SQL, injects one failure, and checks the seven manuscript metrics and five optional legacy metrics against expected values. Its `runs/demo/table3.csv` illustrates the report format using synthetic data. `validate` counts **134 dialogues, 560 turns, and 669 source table-file paths** in the upstream task snapshot.

## Which assets are available?

| Resource | Public snapshot in this repository | Manuscript protocol |
| --- | --- | --- |
| Task data | 134 dialogues, 560 turns, 669 source table files, 2,084 rubric points | Same headline counts. The manuscript uses a taxonomy of 6 domains and 28 subdomains. The public JSON lacks final per-dialogue domain, provenance, and DAG labels. |
| Skills | [293 upstream skill packages](paper-skills/README.md) with [version and license manifest](paper-skills/manifest.json). The historical 292-package snapshot is archived under `legacy/`. | 93 generic + 200 table-specific packages. Use `--asset-profile paper --skills-root paper-skills`. |
| Difficulty and retrieval gold | Legacy difficulty tags and related-table hints | Use reviewed DAG labels, two table-structure flags, and explicit required table paths. Legacy hints can refer to extracted worksheet names that are absent from the workspace. |
| Results | Raw benchmark resources and reproducible smoke tests | The run and score commands generate new results. Manuscript result logs and the original judge configuration are separate inputs. |

The bundled JSON retains its original content, including an empty user query in `tab_9f3109c568f4` at `idx=1`. The pinned upstream archives and public supplement are under [legacy](legacy). Their provenance and hashes are in [the upstream inventory](legacy/UPSTREAM.md).

## Run a historical-snapshot pilot

Prepare one task and inspect the isolated workspace without contacting a model provider:

```bash
python benchmark.py subset --tasks legacy/task.json --task-id tab_a72465b3c243 --out runs/pilot.json
python benchmark.py run-nanobot --tasks runs/pilot.json --data-root assets/data --asset-profile upstream --skills-root assets/Skill_Pools --skill-mode full-skill --config legacy/.nanobot/config.example.json --prepare-only --k 1 --out runs/nanobot-prep
```

For a model run, install a compatible [Nanobot runtime](https://github.com/HKUDS/nanobot) in the same Python environment, set the model and provider in a local copy of the example config, and pass that config while omitting `--prepare-only`. The direct adapter was smoke-tested with Nanobot 0.1.5.post3 and a local mock model endpoint. Use a fresh output directory. The environment-variable placeholders in the example allow credentials to stay outside Git. Use `run-codex` or `run-claude` with `--model` and, if needed, `--bin` for those authenticated CLIs.

The historical snapshot mode labels are `upstream-no-skill`, `upstream-basic-only`, `upstream-domain-only`, and `upstream-full`. These labels appear in output even when the corresponding CLI selector is used.

## Run the manuscript protocol

1. Prepare a frozen, reviewed task file. The demo's `runs/demo/tasks.json` provides the annotated schema. Run `python benchmark.py validate --strict --tasks paper-tasks.json`.
2. Use the [released skill pool](paper-skills/README.md) with `--asset-profile paper --skills-root paper-skills`. The loader validates both pool sizes and disallows overlapping package names. Review any task-level skill labels against the released inventory before using skill diagnostics.
3. Run each desired condition: `no-skill`, `generic-only`, `table-only`, `full-skill`. Use the same task file, runtime settings, and `--k 3` for all conditions. Keep each run in a separate output directory. Table hints are disabled by default.
4. Run the judge and scorer. The example uses an independent, authenticated Codex judge. The rules-only path, obtained by omitting both judge flags, is useful for smoke tests and does not produce RQ.

```bash
python benchmark.py run-nanobot --tasks paper-tasks.json --data-root assets/data --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config local-nanobot.json --k 3 --out runs/nanobot-full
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
