# Data and release scope

The review snapshot provides the 293 released skill packages, SkillTab-Eval code, and a runnable synthetic example. Full replication of the paper results requires the frozen task annotations, source files cleared for distribution, the recorded execution and scoring configurations, and original run traces.

## Historical task and table snapshot

The earlier task manifest has 134 dialogue records, 560 turn records, and 669 task-associated table-file paths. One turn has an empty user query. The 669 file entries comprise 335 distinct byte sequences by SHA-256. The task manifest does not contain the reviewed five-way DAG labels, the two difficulty annotations, source-group labels, or the six-domain and 28-subdomain labels reported in the paper. The earlier dialogue goals and ordered user-query fields match records in the public [task manifest from GitHub user 201983290498, repository 1144922856](https://api.github.com/repositories/1144922856/contents/dataset/samples.json?ref=main). This comparison concerns the archived snapshot.

## Corrected review edition

[dataset/tasks.json](../dataset/tasks.json) contains the actual questions, scoring points and file references. It adapts the [upstream task.json in evaluation.zip](https://github.com/zzdcn/SkillTab-Bench/blob/f34e6f999beab00c046fa072c41b56732450c793/evaluation.zip) under the [repository license](../LICENSE). The [source archive](../dataset/Source_Data.zip) contains 335 distinct files from the [upstream archive](https://github.com/zzdcn/SkillTab-Bench/blob/f34e6f999beab00c046fa072c41b56732450c793/Source_Data.zip). The same ZIP includes the unmodified metal fabrication CSV at `Source_Data/tab_bdd3f8900b89/金属_金属.csv` under the [upstream Apache 2.0 license](../dataset/LICENSE-metal.txt). Source terms apply. These artifacts are post-submission supplements. The corrected edition differs from the historical inputs as follows.

- The empty second question in tab_9f3109c568f4 was restored from tab_e36d50f712d5. Both have matching source data and the same other questions. Their instructions differ but all four question texts now coincide. There are 134 records and 133 distinct ordered question sequences. These two records are not independent evidence.
- Three references in tab_bdd3f8900b89 require a missing metal fabrication CSV. The [supplement](https://api.github.com/repositories/1144922856/contents/dataset/tables/chinese_table/%E9%87%91%E5%B1%9E/%E9%87%91%E5%B1%9E_%E9%87%91%E5%B1%9E.csv?ref=f70f134f63e4a7b0c4d15b2540953b5e95388586) provides the underlying rows. Labor, machinery and base-price differences are 1.3%, 1.1% and 25.9%. The archive stores one copy of each of 336 original input files and includes 333 additional candidate tables (293 Chinese and 40 English). Each task stages its own set of files. The default manifest assigns 546 distinct files across 134 tasks, with 669 task–file assignments (4.99 per task). The other 123 files remain in the archive. The validator reports distinct assigned paths in `unique_source_tables`.
- Turn indices start at zero. One scoring point in tab_52252facfbb1 describes the type of contact rather than reproducing a person's name and number. The five turns in tab_99eca1714b4e use criteria based on changes in cement and pig iron inventories relative to the start of 2019. This task shares the cement workbook with tab_229ef89aa376.
- Each turn's `related_tables` resolves source references to workspace file paths, including sheet aliases, translated pivot names and a vehicle-category filename typo. Run `python prepare_tasks.py --out runs/inputs` to unpack the bundled files and create `runs/inputs/tasks.json` locally. Use this local manifest for TRR. Its `required_tables` is the union of those paths. The tracked manifest omits this aggregate and returns N/A for TRR without it. This operational file-level proxy for TRR collapses sheets within one workbook. It is not independently adjudicated gold. TRR also requires observed file access. Table hints are off by default.
- No skill names are prescribed. The agent chooses from the experimental pool. Each dialogue includes its DAG class, task and table difficulty, and authoring group in `annotation`.

## Derived annotations

[Derived annotations](../dataset/derived_annotations.json) are a separate post-submission analysis keyed by task ID. They do not establish the original experimental strata. The loader does not use them as expert labels.

- For each task, `multi_sheet` is true if any supplied Excel workbook has multiple worksheets. Multiple separate files alone do not qualify. `complex_header_signal` indicates a possible complex header in at least one supplied file. The heuristic checks for vertical or partial-width horizontal merges starting in the first four spreadsheet rows or line breaks in a CSV header. It can miss unmerged hierarchical headers or mistake decorative merges for structure.
- The file-level proxy uses the same union as the local loader. It is not an observed TRR score.

The default tasks use 210 of the additional candidate tables (177 Chinese and 33 English). For results on this edition, evaluate agents on its workspaces and keep the corresponding traces. Both ordinary and strict validation support the public task format. This edition supports task execution but cannot independently reproduce the published scores, difficulty ablations or authoring-source comparison. Do not equate new scores from the corrected edition with the original results.

## Evaluation inputs

Use the deterministic demo to check the schema, skill staging, and metric aggregation. Computing the reported experimental values requires the finalized benchmark records and complete run and judge evidence. The synthetic output cannot be used as experimental evidence. The released skill inventory is grouped by primary purpose, and the [skill notes](../paper-skills/README.md) describe known examples that cross group boundaries.
