# SkillTab-Bench skill pool

This inventory contains 293 existing upstream skill packages: 217 from GitHub and 76 from ClawHub. The entry files, scripts, and bundled resources preserve the upstream bytes. The [manifest](manifest.json) records each package's source, pinned version, license, selection basis, and file hashes. The [license notices](licenses) and any notices within the individual packages apply to the corresponding files.

| Group | Category | Packages |
| --- | --- | ---: |
| [Generic](generic) | Low-level numerical tools | 6 |
| Generic | Numerical analysis | 50 |
| Generic | Result rendering | 37 |
| [Table-specific](table-specific) | Loading and preprocessing | 50 |
| Table-specific | Multi-table linkage | 40 |
| Table-specific | Table manipulation | 50 |
| Table-specific | Table computation | 60 |
| **Total** | | **293** |

Use `--asset-profile paper --skills-root paper-skills` from the repository root. The four access conditions expose 0, 93, 200, and 293 packages. See the [repository README](../README.md#run-the-manuscript-protocol) for commands.

Classification follows each package's primary purpose. Five generic packages include examples involving tabular input. Some upstream workflows require extra dependencies or reference files from their original projects. The [validation record](verification.json) covers integrity and task workspace preparation. Evaluating skill-specific metrics requires reviewed task labels for this inventory and recorded skill events.
