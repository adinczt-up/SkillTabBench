## Description:

Chart is a local-first chart generation engine for trends, comparisons, distributions, and quick visual explanations.

This skill is ready for commercial/non-commercial use.

## Publisher:

[projectsnowwork](https://clawhub.ai/user/projectsnowwork)

### License/Terms of Use:

MIT-0

## Use Case:

Developers, analysts, and external users use this skill to choose simple chart types and generate reusable local chart images from inline labels and values.

### Deployment Geography for Use:

Global

## Known Risks and Mitigations:

Risk: Local chart files and chart metadata are stored under ~/.openclaw/workspace/memory/chart.

Mitigation: Install only where local chart history can be retained, and remove that directory when saved chart outputs are no longer needed.

Risk: Server security guidance notes minor local file-safety and chart-ID collision issues.

Mitigation: Use the skill in a trusted local workspace and review generated output paths and history before relying on or sharing saved charts.

Risk: Server security guidance notes that CSV/JSON support should be described more tightly.

Mitigation: Use the documented inline labels and values workflow unless CSV or JSON handling has been verified separately.

## Reference(s):

- [Chart Philosophy](references/philosophy.md)

## Skill Output:

**Output Type(s):** [Files, Shell commands, Guidance]

**Output Format:** [PNG chart files with terminal text output]

**Output Parameters:** [1D]

**Other Properties Related to Output:** [Stores generated chart images and chart metadata locally under ~/.openclaw/workspace/memory/chart; no network access is required.]

## Skill Version(s):

1.0.0 (source: skill.json, server release metadata)

## Ethical Considerations:

Users should evaluate whether this skill is appropriate for their environment, review any generated or modified files before relying on them, and apply their organization's safety, security, and compliance requirements before deployment.
