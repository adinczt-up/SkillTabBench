## Description:

Provides DuckDB CLI guidance for SQL analysis, data processing, file conversion, and database operations across CSV, Parquet, and JSON files.

This skill is ready for commercial/non-commercial use.

## Publisher:

[camelsprout](https://clawhub.ai/user/camelsprout)

### License/Terms of Use:

MIT

## Use Case:

Developers and data practitioners use this skill to ask an agent for DuckDB CLI commands, SQL examples, file conversion steps, database inspection commands, output formatting, and configuration guidance.

### Deployment Geography for Use:

Global

## Known Risks and Mitigations:

Risk: Generated DuckDB commands can read local data files or write converted outputs.

Mitigation: Review commands before execution, verify file paths and export targets, and use read-only mode for inspection when possible.

Risk: Configuration or editor guidance could change persistent DuckDB settings or open an external editor.

Mitigation: Only modify ~/.duckdbrc or use .edit when persistent configuration changes or external editing are explicitly intended.

## Reference(s):

- [ClawHub Skill Page](https://clawhub.ai/camelsprout/skills/duckdb-cli-ai-skills)
- [DuckDB CLI Overview](https://duckdb.org/docs/stable/clients/cli/overview)
- [DuckDB CLI Arguments](https://duckdb.org/docs/stable/clients/cli/arguments)
- [DuckDB Dot Commands](https://duckdb.org/docs/stable/clients/cli/dot_commands)
- [DuckDB Output Formats](https://duckdb.org/docs/stable/clients/cli/output_formats)
- [DuckDB CLI Editing](https://duckdb.org/docs/stable/clients/cli/editing)
- [DuckDB CLI Autocomplete](https://duckdb.org/docs/stable/clients/cli/autocomplete)
- [DuckDB CLI Syntax Highlighting](https://duckdb.org/docs/stable/clients/cli/syntax_highlighting)
- [DuckDB Safe Mode](https://duckdb.org/docs/stable/clients/cli/safe_mode)

## Skill Output:

**Output Type(s):** [Guidance, Shell commands, Code, Configuration]

**Output Format:** [Markdown with inline bash and SQL code blocks]

**Output Parameters:** [1D]

**Other Properties Related to Output:** [May propose commands that read local data files, write converted outputs, or change DuckDB CLI configuration.]

## Skill Version(s):

1.0.0 (source: ClawHub release evidence)

## Ethical Considerations:

Users should evaluate whether this skill is appropriate for their environment, review any generated or modified files before relying on them, and apply their organization's safety, security, and compliance requirements before deployment.
