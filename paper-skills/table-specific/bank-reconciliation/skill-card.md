## Description:

导入银行流水和账面记录，使用金额、日期、摘要和对方信息匹配交易，生成 JSON 结果和交互式 HTML 对账报告，并标注待确认异常项。

This skill is ready for commercial/non-commercial use.

## Publisher:

[bettermen](https://clawhub.ai/user/bettermen)

### License/Terms of Use:

MIT-0

## Use Case:

Finance teams and their agents use this skill to reconcile bank statement exports against accounting records, tune matching tolerances, and review generated exception reports before manual follow-up.

### Deployment Geography for Use:

Global

## Known Risks and Mitigations:

Risk: The skill handles sensitive financial records from bank statements and accounting exports.

Mitigation: Use a protected working directory, limit retention and sharing of generated files, and treat JSON and HTML outputs as sensitive financial records.

Risk: The generated HTML report can run injected script from crafted input files.

Mitigation: Review or fix the report generation path before installation, prefer json-only mode where practical, and open HTML reports only from trusted and reviewed source files.

Risk: Unpinned runtime dependencies can change behavior across environments.

Mitigation: Install pinned dependencies in an isolated environment before processing production financial data.

## Reference(s):

- [匹配规则参考](references/matching_rules.md)
- [ClawHub skill page](https://clawhub.ai/bettermen/skills/bank-reconciliation)

## Skill Output:

**Output Type(s):** [text, markdown, code, shell commands, configuration, guidance, files]

**Output Format:** [Markdown guidance with bash commands; generated reconciliation outputs are JSON and HTML files.]

**Output Parameters:** [1D]

**Other Properties Related to Output:** [Processes local Excel/CSV financial records; json-only mode can avoid HTML report generation when a visual report is not needed.]

## Skill Version(s):

1.0.0 (source: server release metadata)

## Ethical Considerations:

Users should evaluate whether this skill is appropriate for their environment, review any generated or modified files before relying on them, and apply their organization's safety, security, and compliance requirements before deployment.
