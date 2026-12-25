# Data and release scope

The review snapshot provides the 293 released skill packages, SkillTab-Eval code, and a runnable synthetic example. Full replication of the paper results requires the frozen task annotations, source files cleared for distribution, the recorded execution and scoring configurations, and original run traces.

## Historical task and table snapshot

The earlier task manifest has 134 dialogue records, 560 turn records, and 669 task-associated table-file paths. One turn has an empty user query. The 669 file entries comprise 335 distinct byte sequences by SHA-256. The task manifest does not contain the reviewed five-way DAG labels, the two difficulty annotations, source-group labels, or the six-domain and 28-subdomain labels reported in the paper. The earlier dialogue goals and ordered user-query fields match records in the public [TableAgent-Bench task manifest](https://github.com/201983290498/TableAgentBench/blob/main/dataset/samples.json). This comparison concerns the archived snapshot.

## Corrected review edition

[dataset/tasks.json](../dataset/tasks.json) contains the actual questions, scoring points and file references. It adapts the [upstream task.json in evaluation.zip](https://github.com/zzdcn/SkillTab-Bench/blob/f34e6f999beab00c046fa072c41b56732450c793/evaluation.zip) under the [repository license](../LICENSE). The [source archive](../dataset/Source_Data.zip) matches the [upstream archive](https://github.com/zzdcn/SkillTab-Bench/blob/f34e6f999beab00c046fa072c41b56732450c793/Source_Data.zip) byte for byte. The [metal fabrication CSV](../dataset/metal.csv) is included unmodified with the [upstream license](../dataset/LICENSE-TableAgentBench.txt). Source terms apply. These artifacts are post-submission supplements. The corrected edition differs from the historical inputs as follows.

- The empty second question in tab_9f3109c568f4 was restored from tab_e36d50f712d5. Both have matching source data and the same other questions. Their instructions differ but all four question texts now coincide. There are 134 records and 133 distinct ordered question sequences. These two records are not independent evidence.
- Three references in tab_bdd3f8900b89 require a missing metal fabrication CSV. The [supplement](https://github.com/201983290498/TableAgentBench/blob/f70f134f63e4a7b0c4d15b2540953b5e95388586/dataset/tables/chinese_table/金属/金属_金属.csv) provides the underlying rows. Labor, machinery and base-price differences are 1.3%, 1.1% and 25.9%. The corrected input has 670 paths (669 original plus one supplement), representing 336 byte-distinct files. The validator counts paths in `unique_source_tables`.
- Turn indices start at zero. One scoring point in tab_52252facfbb1 describes the type of contact rather than reproducing a person's name and number. All other scoring points are unchanged.
- Each turn's `related_tables` resolves source references to workspace file paths, including sheet aliases, translated pivot names and a vehicle-category filename typo. Run `python prepare_tasks.py --out runs/inputs` to unpack the bundled files and create `runs/inputs/tasks.json` locally. Use this local manifest for TRR. Its `required_tables` is the union of those paths. The tracked manifest omits this aggregate and returns N/A for TRR without it. This operational file-level proxy for TRR collapses sheets within one workbook. It is not independently adjudicated gold. TRR also requires observed file access. Table hints are off by default.
- No skill names are prescribed. The agent chooses from the experimental pool. The task manifest omits unverified labels. No random group assignments are included.

## Derived annotations

[Derived annotations](../dataset/derived_annotations.json) are a separate post-submission analysis keyed by task ID. They do not establish the original experimental strata. The loader does not use them as expert labels.

- DAG candidates normalize legacy pattern names for 115 records and use question-based inference for 17. The two repeated sequences lack a demonstrated merge and have no candidate. Task difficulty counts turns above four and membership in Branch-Merge or Mesh as one condition each. Zero, one and two conditions correspond to Easy, Medium and Hard.
- Table screening counts a multi-sheet workbook and a complex-header signal across all supplied files. The heuristic checks for vertical or partial-width horizontal merges starting in the first four spreadsheet rows or line breaks in a CSV header. It can miss unmerged hierarchical headers or mistake decorative merges for structure.
- The file-level proxy uses the same union as the local loader. It is not an observed TRR score. Authoring source is null because the task records do not identify the drafting process.

Use ordinary validation. This edition supports task execution but cannot independently reproduce the published scores, difficulty ablations or authoring-source comparison. Do not equate new scores from the corrected edition with the original results.

## Evaluation inputs

Use the deterministic demo to check the schema, skill staging, and metric aggregation. Computing the reported experimental values requires the finalized benchmark records and complete run and judge evidence. The synthetic output cannot be used as experimental evidence. The released skill inventory is grouped by primary purpose, and the [skill notes](../paper-skills/README.md) describe known examples that cross group boundaries.
