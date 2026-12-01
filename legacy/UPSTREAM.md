# Upstream snapshot

Source: [zzdcn/SkillTab-Bench at f34e6f9](https://github.com/zzdcn/SkillTab-Bench/tree/f34e6f999beab00c046fa072c41b56732450c793). The original MIT notice is preserved in the [repository license](../LICENSE). The archives and PDF remain byte-identical to the pinned upstream Git objects. Individual third-party datasets and skills retain their original attribution and license terms.

| Upstream file | SHA-256 |
| --- | --- |
| `Source_Data.zip` | `ec9b75371dbb9f8b0a6df8b3554e793d110974b09848965fe85c77d387b3f31f` |
| `Skill_Pools.zip` | `ae4feab67f9535758240f035b39c5e425ac7e0975f25ba9b28b3e70cb6fa4cb2` |
| `evaluation.zip` | `c78f70da96238b17ec841992e9b4440642c48e20dfbd6999a74d6d14ff9099fd` |
| `Data Details in SkillTab-Bench.pdf` | `434cae27326a9b44feb5e017b42f795f8835bef3cf1bc10b67aebcfa57331f87` |

`task.json` and `evaluation/evaluate_task_outputs.py` are extracted unchanged from `evaluation.zip`. The extracted `evaluation/run_isolated_task.py` also supports BOM-aware JSON loading, contained table staging, multiline skill descriptions and direct Nanobot usage capture. The example config uses environment variables. `README.upstream.md` records the original upstream documentation. For runnable paths use the current [README](../README.md).

The upstream appendix and archives describe the public snapshot. Its 8 basic and 284 domain-specific packages precede the manuscript's 93 generic and 200 table-specific skill inventory.
