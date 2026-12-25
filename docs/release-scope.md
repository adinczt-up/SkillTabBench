# Data and release scope

The review snapshot provides the 293 released skill packages, SkillTab-Eval code, and a runnable synthetic example. Full replication of the paper results requires the frozen task annotations, source files cleared for distribution, the recorded execution and scoring configurations, and original run traces.

## Historical task and table snapshot

The earlier task manifest has 134 dialogue records, 560 turn records, and 669 task-associated table-file paths. One turn has an empty user query. The 669 file entries comprise 335 distinct byte sequences by SHA-256. The task manifest does not contain the reviewed five-way DAG labels, the two difficulty annotations, source-group labels, or the six-domain and 28-subdomain labels reported in the paper. The earlier dialogue goals and ordered user-query fields match records in the public [TableAgent-Bench task manifest](https://github.com/201983290498/TableAgentBench/blob/main/dataset/samples.json). This comparison concerns the archived snapshot.

The raw table archive is withheld from the review snapshot pending file-specific redistribution verification. The earlier task export, bundled 292-skill archive, and older construction supplement were also excluded. The code under `legacy/evaluation/` remains to support the Nanobot adapter, skill description parsing, and historical log import. The source-code license is listed in the repository, and the released skill packages carry their upstream notices.

## Local import outputs

The importer preserves question text and scoring points, renumbers turns from zero, and omits legacy skill assignments. Agents select from the condition's pool. A per-turn table list is carried over only when every listed path matches a declared workspace file. Keep table hints disabled.

| File | Intended use |
| --- | --- |
| archive_134_not_for_scoring.json | Historical inventory, 560 turns and 669 paths. Contains the original empty question. |
| tasks.json | Trial inputs, 132 dialogues, 552 turns and 631 paths. Excludes tab_bdd3f8900b89 (missing metal fabrication table) and tab_9f3109c568f4 (empty second question). Other dialogues have not been exhaustively audited. |
| case.json | One of the 132 tasks, tab_3ac3fb106c03. The first three turns query Japan, the euro area and the US. The fourth compares all three. Only this case has checked required-table paths. TRR additionally requires observed table accesses. |
| verification.json | Archive checksums, counts, exclusions and arithmetic checks. |

Use ordinary validation for these inputs. They cannot reproduce the published aggregates, difficulty ablations or authoring-source comparison. Missing source labels, difficulty and DAG annotations are omitted. No random group assignment is used. The optional skill diagnostics are outside this import protocol.

## Evaluation inputs

Use the deterministic demo to check the schema, skill staging, and metric aggregation. Computing the reported experimental values requires the finalized benchmark records and complete run and judge evidence. The synthetic output cannot be used as experimental evidence. The released skill inventory is grouped by primary purpose, and the [skill notes](../paper-skills/README.md) describe known examples that cross group boundaries.
