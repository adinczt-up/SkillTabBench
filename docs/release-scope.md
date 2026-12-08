# Data and release scope

The review snapshot provides the 293 released skill packages, SkillTab-Eval code, and a runnable synthetic example. Full replication of the paper results requires the frozen task annotations, source files cleared for distribution, the recorded execution and scoring configurations, and original run traces.

## Historical task and table snapshot

The earlier task manifest has 134 dialogue records, 560 turn records, and 669 task-associated table-file paths. One turn has an empty user query. The 669 file entries comprise 335 distinct byte sequences by SHA-256. The task manifest does not contain the reviewed five-way DAG labels, the two difficulty annotations, source-group labels, or the six-domain and 28-subdomain labels reported in the paper. The earlier dialogue goals and ordered user-query fields match records in the public [TableAgent-Bench task manifest](https://github.com/201983290498/TableAgentBench/blob/main/dataset/samples.json). This comparison concerns the archived snapshot.

The raw table archive is withheld from the review snapshot pending file-specific redistribution verification. The earlier task export, bundled 292-skill archive, and older construction supplement were also excluded. The code under `legacy/evaluation/` remains to support the Nanobot adapter, skill description parsing, and historical log import. The source-code license is listed in the repository, and the released skill packages carry their upstream notices.

## Evaluation inputs

Use the deterministic demo to check the schema, skill staging, and metric aggregation. Computing the reported experimental values requires the finalized benchmark records and complete run and judge evidence. The synthetic output cannot be used as experimental evidence. The released skill inventory is grouped by primary purpose, and the [skill notes](../paper-skills/README.md) describe known examples that cross group boundaries.
