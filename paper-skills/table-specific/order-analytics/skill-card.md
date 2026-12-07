## Description:

Order Analytics converts Excel or CSV order data into an interactive six-tab HTML dashboard covering revenue trends, monthly comparisons, time slots, customer structure, review-channel traffic, and operational recommendations.

This skill is ready for commercial/non-commercial use.

## Publisher:

[minibeanai](https://clawhub.ai/user/minibeanai)

### License/Terms of Use:

MIT-0

## Use Case:

External business operators and analysts use this skill to turn order records for venues, restaurants, retail, or service appointments into a responsive HTML analytics report and practical operating plan.

### Deployment Geography for Use:

Global

## Known Risks and Mitigations:

Risk: Order data can contain customer identifiers such as phone numbers or user IDs.

Mitigation: Use pseudonymous customer IDs where possible and avoid placing raw identifiers in generated reports.

Risk: Generated dashboards can expose sensitive business metrics and operational recommendations.

Mitigation: Treat generated HTML reports as sensitive business material and limit storage and sharing accordingly.

Risk: The HTML template can load Chart.js and Google Fonts from public CDNs.

Mitigation: For safer offline or controlled deployment, replace CDN references with bundled or integrity-pinned assets.

Risk: The optional Pillow install advice in the artifact uses a system-package override.

Mitigation: Install optional Python dependencies in an isolated virtual environment with pinned versions.

## Reference(s):

- [ClawHub skill page](https://clawhub.ai/minibeanai/skills/business-data-analysis)
- [Server-resolved GitHub repository](https://github.com/MinibeanAI/business-data-analysis)
- [Data processing specification](references/data-processing.md)
- [Color theme specification](references/color-themes.md)
- [HTML report template specification](references/html-template.md)
- [Example badminton dashboard](references/example-badminton.html)
- [Chart.js CDN dependency](https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js)
- [Google Fonts stylesheet dependency](https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@300;400;500;600&family=Noto+Sans+SC:wght@300;400;500&family=DM+Mono:wght@400;500&display=swap)

## Skill Output:

**Output Type(s):** [Text, Markdown, Code, Shell commands, Configuration, Guidance]

**Output Format:** [Markdown guidance with inline Python, HTML, CSS, and JavaScript snippets that supports producing an interactive HTML report.]

**Output Parameters:** [1D]

**Other Properties Related to Output:** [Uses local Excel or CSV order inputs and optional logo or color-theme inputs; generated HTML may load Chart.js and Google Fonts unless assets are bundled or pinned.]

## Skill Version(s):

0.1.0 (source: server release metadata)

## Ethical Considerations:

Users should evaluate whether this skill is appropriate for their environment, review any generated or modified files before relying on them, and apply their organization's safety, security, and compliance requirements before deployment.
