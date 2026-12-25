# Migration log

## Corrected review edition

- Publish 134 dialogue records directly. Restore one question, resolve the missing CSV through a supplementary source, normalize file references and document repeated queries.

## Historical task import

- Add a checksum-pinned offline importer, a four-turn CPI case and scoring checks. Document the two held-out records and limits of the historical trial set.

## 2026-12-08

- Prepare a review-only snapshot with the 293 released skill packages, evaluation adapters, and an offline example. Remove the obsolete supplement and legacy data bundles from this snapshot. See the [release scope](docs/release-scope.md).

## 2026-12-07

- Add the [293-package upstream release](paper-skills/README.md), including the pinned source, applicable licenses and per-file hashes. Document how to use it in the four manuscript conditions and keep the earlier 292-package archive available for historical runs.
- Verify package integrity and prepare one Nanobot task in each of the four conditions without a provider call.

## 2026-12-01

- Imported the pinned public table, skill, and evaluation archives, plus the public data supplement. Preserved upstream attribution and Git object identities. Extracted the task manifest and legacy Nanobot entry points so they are directly usable.
- Adopted four manuscript skill conditions and seven primary metrics. Old basic and domain-specific skill archives remain available under explicit upstream labels. The five historical skill diagnostics are available as an audit option.
- Defined group and repetition keys, missing-observation semantics, difficulty validation, and reproducible Table 3, Table 4 and difficulty-ablation exports. The appendix export keeps separate per-tier absolute scores, paired deltas and observation counts.
- Aligned the shared adapter prompt, skill discovery and session handling. Nanobot accepts an environment-variable provider config and captures per-turn usage from compatible runtime versions.

Validation covered all 134 public dialogues, 560 turns, 669 referenced source paths, the original archive skill counts, and one real public task staged in all four upstream conditions. A deterministic example verified all seven manuscript metrics, the five optional diagnostics, incomplete-grid rejection and the difficulty-ablation pairing. Nanobot 0.1.5.post3 completed a two-turn synthetic scenario against a localhost mock API, including an actual CSV read, conversation history, provider usage and reviewed retrieval telemetry. This release does not include the original production experiment logs, judge setup or final reviewed skill inventory.
