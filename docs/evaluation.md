# SkillTab-Eval protocol

This repository follows the manuscript's four skill-access conditions, two difficulty axes, and seven primary metrics. The release makes the operational choices below explicit so runs can be replicated when the frozen inputs are available.

## Tasks and difficulty

Each `task_id` identifies one dialogue. A turn is one user query and its corresponding response. `subquestions` contain stable DAG node IDs, question text, and turn indices. A turn may cover multiple nodes. `question_edges` list directed prerequisites as `[before, after]`. An edge requires an actual informational dependency. Independent steps may be reordered.

The five analysis categories are `comparison`, `trend`, `distribution`, `anomaly`, and `correlation`. The five DAG labels are `chain`, `tree`, `branch_merge`, `star`, and `mesh`. Task-side difficulty counts two conditions: more than four turns, and a Branch-Merge or Mesh DAG. Table-side difficulty counts two separately annotated conditions stored in `table_features`: `multi_sheet` and `complex_header`. Each axis maps zero, one, or two conditions to `easy`, `medium`, or `hard`.

Keep the LLM-assisted and human-written subsets distinguishable using `provenance` values `synthetic_reviewed` and `expert_written`. Preserve the concrete questions, verified answers or scoring points, table paths, and the sources used to verify them during expert review. The deterministic demo uses `demo` provenance. The public snapshot provides `score_points` and historical hints. A final annotated release should add the reviewed node, difficulty, provenance, and required-table fields instead of inferring them from legacy metadata.

Each `data_assets` entry has a path relative to the data root and an `env_path` relative to the workspace. `required_tables` lists the reviewed gold asset identifiers using those workspace paths. `score_points` lists the applicable scoring criteria for each turn. Use the generated demo task as a runnable example and `validate --strict` on newly annotated tasks.

## Execution

- Every repetition has a new workspace and session. User queries are replayed in their fixed order, and the same session carries prior responses forward. A wrong answer can affect downstream turns. Execution errors and timeouts end that repetition, with answered turns retained.
- The four manuscript conditions change the visibility of the [released skill packages](../paper-skills/README.md). In `paper` mode, No Skill, Generic-only, Table-only, and Full Skill expose 0, 93, 200, and 293 packages, respectively. Each adapter stages the same files and uses the same native tool policy for its four conditions. Agents discover summaries in `benchmark_skill_catalog.json` and open the full `SKILL.md` when needed. Gold answers, scoring points, and required-table lists are kept out of agent prompts. The optional hints flag makes an explicitly different protocol.
- The Nanobot adapter requests a 32,000-token context window and temperature 0. It defaults to 70 iterations per turn. An iteration is a native Nanobot budget unit and may differ from an individual tool call. Codex and Claude Code use their own CLI sandbox, permission, context, and retry settings. Record runtime and provider versions, proxy behavior, served model, actual budgets, tool access and token accounting before making matched comparisons. A cumulative trajectory can consume more tokens than any single context window.
- Treat upstream tables and skill packages as external inputs. Run reviewed skills in an isolated environment with benchmark files and experiment-only credentials. The prompt is shared across adapters, while workspace restrictions are applied by each underlying runtime. Study results that require identical low-level isolation should use the same verified execution environment.

## Judging and aggregation

Use three independent repetitions for the manuscript report. Every selected condition must have the same task IDs and a complete repetition grid. When a run fails, preserve an explicit `failed` record. The default aggregation averages runs equally for a condition and keeps per-metric coverage. The binary grading convention below is implemented in this release. Align it with the research team's frozen protocol before comparing with historical results.

For the appendix difficulty ablations, pass `--difficulty-ablation` to the scoring command with both No Skill and Full Skill records for the same framework, model, judge and protocol. The export reports paired absolute scores and Full Skill minus No Skill for Avg@k and TC by task-side difficulty, and for Avg@k, TRR and TC by table-side difficulty. It retains sample counts and uses only pairs where both values are observed for each metric. Avg@k and TRR are proportions in this CSV. Multiply their differences by 100 for percentage points. TC is in tokens.

| Metric | Operational definition |
| --- | --- |
| Avg@k | A completed run passes when every expected turn has an answer and all its rubric points pass. Average the binary verdict across the selected repetitions and tasks. |
| RQ | Mean of fluency, logical consistency and relevance for the final expected answer, each in `[0,1]`. Missing final answers have no RQ. |
| SC | Proportion of the run's applicable rubric points judged to pass. Per-turn SC is also recorded. Missing answers fail the expected points. |
| Avg@k-turn | A turn passes when it has an answer and every applicable point passes. Average over turns within a run, then across the selected repetitions and tasks. |
| RQ-turn | Apply the same rubric as RQ to each scored turn. Average observed turn scores within a run, then across runs. |
| TRR | Size of the intersection of verified retrieved assets and required assets divided by the number of required assets. Retrieval evidence is required to compute it. |
| TC | Input plus output token usage across the agent trajectory. Judge usage is excluded. A turn with unavailable usage makes trajectory TC unavailable. |

The independent judge command accepts an authenticated Codex model and uses the rubric prompt in `execution.py`. It saves the prompt and raw responses alongside the judged records. Freeze the judge model and protocol and report human agreement before using it for manuscript claims. The public rule evaluator supports smoke tests and emits no RQ. The code does not infer the original experimental judge from the manuscript.

Codex usage is taken from the turn completion event. The Claude Code adapter includes the reported cache creation and cache read input fields. Nanobot uses observed aggregate prompt and completion counts on runtime versions that expose them. An unavailable value remains null, and the CSV reports the number of usable observations. Record provider-specific billing or cache conventions separately when comparing systems.

## Reviewed telemetry

For TRR, count a table only if the trajectory provides evidence of successful access to the identified asset, including a successful workbook or sheet read mapped to the declared identifier. Directory listings, workspace availability, hints, and failed opens do not count. The same granularity must be used in `required_tables` and the evidence. Agents can access assets through shell commands, so the runner saves the native traces for review. Use one JSON object per line for `judge --telemetry`:

```json
{"framework":"nanobot","model":"example","skill_mode":"full-skill","protocol":"paper/no-hints","task_id":"demo_department_pay","rep":1,"trace":{"tables":["salaries.csv"],"loaded":["join-csv"],"invoked":["join-csv"]},"evidence":[{"event":"table_open_success","asset":"salaries.csv","file":"session.jsonl","line":18}]}
```

Omit an unobserved field. An empty list records a completed observation with no events of that type. Use `turns` with `idx` and `tokens` to supply verified usage when the adapter did not observe it. The scorer preserves separate coverage for each metric.

`--include-skill-diagnostics` enables the historical skill metrics SR-F1, SUR, SKN, SOA and TPSR in summary and run-level reports. These require appropriate trace events and, for plan-based metrics, `skill_plans` gold. A plan's `slots` list acceptable aliases for each capability, with alternative complete plans listed independently. `edges` represent genuine prerequisites. The demo tests two valid plans and reversed dependency order. The paper CSV exports keep their current metric columns.
