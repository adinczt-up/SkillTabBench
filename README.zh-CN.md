# SkillTab-Bench

[English](README.md)

SkillTab-Bench 用于评估智能体在多轮对话中检索表格、调用技能和分析数据的能力。

| 资源 | 内容 |
| --- | --- |
| [任务](dataset/tasks.json) | 134 个多轮任务，共 560 轮，含逐轮评分标准 |
| [表格](dataset/Source_Data.zip) | 669 份 Excel 和 CSV 文件 |
| [技能](paper-skills/) | 93 个通用技能、200 个表格专用技能 |
| [测评程序](benchmark.py) | 支持 Nanobot、Codex 和 Claude Code |

## 快速开始

使用 Python 3.11 或更高版本，在仓库根目录运行以下命令，准备数据、校验任务并离线检查示例工作区。每次运行请使用新的输出目录。

```bash
python prepare_tasks.py --out runs/inputs
python benchmark.py validate --strict --tasks runs/inputs/tasks.json
python benchmark.py run-nanobot --tasks runs/inputs/case.json --data-root runs/inputs --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config config/nanobot.example.json --prepare-only --k 1 --out runs/cpi-check
```

## 运行测评

安装 Nanobot，参考[配置示例](config/nanobot.example.json)创建本地配置文件 `local-nanobot.json`。配置 Codex 评审工具后，将 `YOUR_JUDGE_MODEL` 替换为评审模型 ID。

```bash
python benchmark.py run-nanobot --tasks runs/inputs/tasks.json --data-root runs/inputs --asset-profile paper --skills-root paper-skills --skill-mode full-skill --config local-nanobot.json --k 3 --out runs/nanobot-full
python benchmark.py judge --tasks runs/inputs/tasks.json --runs runs/nanobot-full/raw_runs.jsonl --judge-model YOUR_JUDGE_MODEL --judge-logs runs/judge-nanobot-full --out runs/nanobot-full/graded.jsonl
python benchmark.py score --tasks runs/inputs/tasks.json --runs runs/nanobot-full/graded.jsonl --k 3 --out runs/paper-summary
```

通过 `--skill-mode` 选择 `no-skill`、`generic-only`、`table-only` 或 `full-skill`。其他框架的用法见 `python benchmark.py run-codex --help` 和 `python benchmark.py run-claude --help`。
