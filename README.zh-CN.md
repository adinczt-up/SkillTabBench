# SkillTab-Bench

[English](README.md) · [任务清单](dataset/tasks.json) · [数据来源与范围](docs/release-scope.md) · [测评协议](docs/evaluation.md)

SkillTab-Bench 用于评估智能体在工业多表分析中定位表格、选择技能和跨轮使用信息的能力。仓库包含任务、表格、技能包，以及适用于 Nanobot、Codex 和 Claude Code 的测评代码。

| 资源 | 内容 |
| --- | --- |
| [任务清单](dataset/tasks.json) | 134 条对话记录，共 560 轮，每轮附有评分标准。 |
| [配套表格](dataset/) | 表格池共 669 份不同文件，默认使用 546 份，另有 123 份备用。共享文件在每个使用它的任务中各计一次，134 个任务合计分配 669 次，平均每个任务 4.99 份。 |
| [技能池](paper-skills/README.md) | 93 个通用技能、200 个表格专用技能。智能体从当前实验条件允许的技能池中自主选择。 |

## 离线快速验证

在仓库根目录使用 Python 3.11 或更高版本。以下命令只依赖标准库，无需联网或配置 API 密钥。每次运行请使用新输出目录。

```bash
python prepare_tasks.py --out runs/inputs
python benchmark.py validate --tasks runs/inputs/tasks.json
python benchmark.py run-nanobot --tasks runs/inputs/case.json --data-root runs/inputs --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config config/nanobot.example.json --prepare-only --k 1 --out runs/cpi-check
```

第一条命令校验原始文件的 SHA-256 摘要，解压任务使用的 546 份文件并生成本地评分清单。示例任务使用日本、欧元区和美国的 CPI 数据，共 4 轮。准备阶段只布置表格和技能，不调用模型。文件数量和算术检查结果保存在 `runs/inputs/verification.json`。如需单独测试评分流程，可运行 `python benchmark.py demo --out runs/demo`，该演示使用合成数据。

## 运行模型测评

安装兼容的 Nanobot 运行环境，参照[配置示例](config/nanobot.example.json)创建本地文件 `local-nanobot.json`。请使用隔离工作区，避免提交密钥和运行日志。下例使用已配置的 Codex 评审模型。将 `YOUR_JUDGE_MODEL` 换成实际模型 ID。没有经过核验的工具调用记录时，省略 `--telemetry reviewed-telemetry.jsonl`。

```bash
python benchmark.py run-nanobot --tasks runs/inputs/tasks.json --data-root runs/inputs --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config local-nanobot.json --k 3 --out runs/nanobot-full
python benchmark.py judge --tasks runs/inputs/tasks.json --runs runs/nanobot-full/raw_runs.jsonl --judge-model YOUR_JUDGE_MODEL --judge-logs runs/judge-nanobot-full --telemetry reviewed-telemetry.jsonl --out runs/nanobot-full/graded.jsonl
python benchmark.py score --tasks runs/inputs/tasks.json --runs runs/nanobot-full/graded.jsonl --k 3 --out runs/paper-summary
```

四种实验条件 `no-skill`、`generic-only`、`table-only`、`full-skill` 分别开放 0、93、200、293 个技能。对比实验应固定任务、模型参数和重复次数，各条件使用独立输出目录，默认关闭表格提示。其他框架的命令参数可通过 `python benchmark.py run-codex --help` 和 `python benchmark.py run-claude --help` 查看。

## 理解结果

七项指标为 Avg@k、RQ、TC、SC、RQ-turn、Avg@k-turn 和 TRR。`summary.csv` 记录汇总结果和指标覆盖范围，`scores.jsonl` 保存逐次结果。缺少观测依据的指标显示为 N/A。

TRR 按文件计算。每条任务的参考集合由各轮关联文件取并集得到，命中数以执行轨迹中成功读取的参考文件数为准。同一工作簿的多个工作表计为一个文件。

[任务标注](dataset/annotations.json) 通过 `task_id` 与任务对应，也可直接读取每条任务的 `annotation` 字段。四项标签为 DAG 类型、任务难度、表格难度和构造来源。使用 `--difficulty-ablation` 对比相同配置下的 `no-skill` 和 `full-skill` 结果。

请参阅[数据来源说明](docs/release-scope.md)、[仓库许可证](LICENSE)和[技能许可文件](paper-skills/licenses)。原始资料可能含有联系方式，请仅在测评所需范围内处理，避免在输出中展示个人信息。
