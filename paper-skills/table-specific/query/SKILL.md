---
name: query
description: Execute SQL against attached databases or raw data files using DuckDB, with read-only safety by default, write dry-run previews, and result export. Use whenever the user asks to query, analyze, aggregate, join, filter, or export data — in natural language or SQL — or says things like "how many", "top 10", "summarize", "join these", or "export to parquet". Also read state with `query.py state` before generating SQL.
---

# query — run SQL through the DuckDB session

The script restores the shared session (`.duckdb-skills/state.sql`) via
`duckdb -init`, enforces read-only unless `--write-mode` is passed, and returns a
JSON envelope (`results`, `notices`). You generate the SQL; the script executes it.

## Commands

```
python <skill_dir>/scripts/query.py exec "SELECT ..." [--write-mode] [--dry-run --preview-sql "..."]
python <skill_dir>/scripts/query.py export "SELECT ..." --to out.parquet [--format parquet|csv|json] [--force]
python <skill_dir>/scripts/query.py state
```

## Mode selection

- **Session mode** (state file exists, input names tables/views or is natural
  language): generate SQL against the aliases/views listed by `query.py state`;
  prefer the `-- @schema:` metadata (column names, types, row counts) over guessing.
- **Ad-hoc mode** (no state file, or the SQL reads a file directly): let DuckDB
  read the file inline, e.g. `FROM 'data.csv' SELECT * LIMIT 10;`. Attached
  databases stay available even when file reads are mixed in.

## Plan & Confirm — always offer a plan before running when ANY of these hold

| Trigger | Show the user |
|---|---|
| Multi-table JOIN or subquery | the full SQL + which keys join which tables |
| Any source > 1M rows (check `state` row counts) with no LIMIT/aggregate | the plan + a LIMIT/aggregate variant |
| Any write (INSERT/UPDATE/DELETE/DELETE/CREATE/DROP/ALTER) | dry-run preview, then re-confirm |
| Ambiguous ask ("last month's sales") | 2–3 candidate SQLs to pick from |

## Writes — the three-step rule

1. **Preview**: `exec "<write stmt>" --dry-run --preview-sql "SELECT ... affected rows ..."`
   — runs inside `BEGIN ... ROLLBACK`, nothing persists. Always construct a
   `--preview-sql` that shows affected rows (e.g. the WHERE-matched subset).
2. **Confirm**: show the preview to the user and get an explicit yes.
3. **Execute**: rerun with `--write-mode` (requires attach-db `--read-write`
   for the target database). Without `--write-mode`, writes are blocked with exit
   code 2 — never try to bypass the guard.

## Friendly SQL cheat sheet (prefer these)

```sql
FROM 'data.csv' SELECT * LIMIT 10;                        -- FROM-first
FROM sales SELECT region, sum(amount) GROUP BY ALL;       -- GROUP BY ALL
SELECT * EXCLUDE (ssn) FROM customers;                    -- column exclusion
SELECT COLUMNS('.*_amt') FROM ledger;                     -- column regex
SELECT * FROM events ORDER BY ALL LIMIT 5;
SELECT * QUALIFY row_number() OVER (PARTITION BY user ORDER BY ts DESC) = 1;
FROM t SELECT id, list(x) AS xs GROUP BY id;              -- LIST aggregation
SELECT * FROM a ASOF JOIN b USING (ts);                   -- as-of joins
```

DuckDB reads CSV/JSON/Parquet inline; `read_csv('f.csv', auto_detect=true)`,
`read_json('f.jsonl', format='newline_delimited')`. When unsure about syntax,
use the duckdb-docs skill instead of guessing.

## Output & errors

- Default format is JSON (typed values); `--format markdown/table` for display,
  `export` for files. Results are truncated at `--max-rows` (default 500) with a
  notice — refine the query or export instead of paging through giant outputs.
- The envelope's `hint` field maps common failures to the next step (read-only
  attach, locked file, syntax error → duckdb-docs, missing env var). Follow it.
- Missing-secret errors list the exact environment variable names to set.
- If a query runs > 5s, a notice suggests filters/aggregation — relay it rather
  than silently re-running bigger queries.
