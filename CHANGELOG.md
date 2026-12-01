# Migration log

## 2026-12-01

- Imported the pinned public table, skill, and evaluation archives, plus the public data supplement. Preserved upstream attribution and Git object identities. Extracted the task manifest and legacy Nanobot entry points so they are directly usable.
- Adopted four manuscript skill conditions and seven primary metrics. Old basic and domain-specific skill archives remain available under explicit upstream labels. The five historical skill diagnostics are available as an audit option.
- Defined group and repetition keys, missing-observation semantics, difficulty validation, and reproducible Table 3, Table 4 and difficulty-ablation exports. The appendix export keeps separate per-tier absolute scores, paired deltas and observation counts.
- Aligned the shared adapter prompt, skill discovery and session handling. Nanobot accepts an environment-variable provider config and captures per-turn usage from compatible runtime versions.

Validation covered all 134 public dialogues, 560 turns, 669 referenced source paths, the original archive skill counts, and one real public task staged in all four upstream conditions. A deterministic example verified all seven manuscript metrics, the five optional diagnostics, incomplete-grid rejection and the difficulty-ablation pairing. Nanobot 0.1.5.post3 completed a two-turn synthetic scenario against a localhost mock API, including an actual CSV read, conversation history, provider usage and reviewed retrieval telemetry. This release does not include the original production experiment logs, judge setup or final reviewed skill inventory.
