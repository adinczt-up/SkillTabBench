---
name: read-file
description: Explore and register any data file for querying — CSV, TSV, JSON, JSONL, Parquet, Avro, Excel, GeoJSON/spatial, SQLite, or Jupyter notebooks, local or remote (S3, GCS, Azure, HTTPS). Use when the user says "look at this file", "what's in this csv/parquet/excel", "load this data", or hands you a data file path or URL. Prints schema, sample rows and row counts, and registers a queryable view in session state.
---

# read-file — explore a data file and make it queryable

The script detects the format from the extension, probes schema + sample rows
with DuckDB, and appends two things to `.duckdb-skills/state.sql`: a
`CREATE OR REPLACE VIEW <name> AS SELECT * FROM read_<fmt>('...')` so the file
is addressable as a plain table, and a `-- @schema:` metadata line (columns,
types, rows) that the query skill reads instead of guessing types.

## Script

```
python <skill_dir>/scripts/read_file.py PATH [--sample 5] [--count auto|always|never]
                                        [--view NAME | --no-view] [--format FMT]
```

PATH may be local, a glob (`data/*.csv`), or remote (`s3://bucket/x.parquet`,
`https://...`). Output: JSON envelope with `columns`, `sample_rows`, `rows`,
`view`, and `suggested_queries`.

## Workflow

1. Run the script on the path the user gave. Do not pre-inspect large files by
   hand — the probe is O(1) for Parquet (metadata only).
2. Read the envelope: report the schema, row count and 2–3 sample values to the
   user, and follow up with the suggested queries via the query skill.
3. If the user asks for a JSON Schema of the file, it is exactly the envelope's
   `columns` array plus `rows`.

## Format notes

| Extension | Reader | Notes |
|---|---|---|
| csv / tsv / gz | `read_csv(auto_detect=true)` | delimiters sniffed; tsv forced |
| json / jsonl / ndjson | `read_json` | ndjson uses `format='newline_delimited'` |
| parquet / avro | `read_parquet` / `read_avro` | count(*) is metadata-only |
| xlsx / xls | `read_xlsx` | excel extension auto-installed |
| geojson / gpkg / shp | `st_read` | spatial extension auto-installed |
| sqlite / db | `ATTACH ... (TYPE SQLITE)` | attached as a database alias |
| ipynb | python-side cell extraction | cells cached as CSV + `_cells` view |

- Remote paths prepend `LOAD httpfs;` to the session; credentials come from
  environment variables via `getenv()` in state.sql (see attach-db).
- `--count auto` skips COUNT(*) for big scanned files (>64MB CSV etc.);
  pass `--count always` to force, or rely on Parquet metadata.
- `--no-view` explores without touching session state (pure read-only peek).

## Errors

- Unsupported extension → error listing supported formats; ask the user or pass
  `--format`.
- Remote load failure → hint suggests installing httpfs while online or checking
  credentials; relay it.
- Never invent a schema in replies: what the envelope returns is the truth.
