#!/usr/bin/env python3
"""read-file skill script.

Explore any data file (CSV / TSV / JSON / JSONL / Parquet / Avro / Excel /
GeoJSON / SQLite / Jupyter notebooks), print schema + sample rows, and register
a named VIEW in the shared session state so the query skill can address the
data as a plain table. Also appends a machine-readable `-- @schema:` comment
for SQL generation without guessing column types.

Usage:
  python read_file.py PATH [--format FMT] [--sample N] [--count auto|always|never]
                       [--view NAME|--no-view] [--state-dir DIR]

PATH may be local (absolute or relative) or remote (s3://, gs://, azure://,
r2://, https://). Output: one JSON envelope on stdout.
"""
import argparse
import csv as csv_mod
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SKILL = "read-file"
REMOTE_SCHEMES = ("s3://", "gs://", "azure://", "r2://", "https://", "http://")
COUNT_LOCAL_MAX_BYTES = 64 * 1024 * 1024  # above this, COUNT(*) on scanned formats is skipped in auto mode

# extension (after stripping compression suffix) -> reader builder
READERS = {
    "csv": lambda p: f"read_csv({p}, auto_detect=true)",
    "tsv": lambda p: f"read_csv({p}, delim='\\t', auto_detect=true)",
    "tab": lambda p: f"read_csv({p}, delim='\\t', auto_detect=true)",
    "json": lambda p: f"read_json({p}, auto_detect=true)",
    "jsonl": lambda p: f"read_json({p}, format='newline_delimited', auto_detect=true)",
    "ndjson": lambda p: f"read_json({p}, format='newline_delimited', auto_detect=true)",
    "parquet": lambda p: f"read_parquet({p})",
    "pq": lambda p: f"read_parquet({p})",
    "avro": lambda p: f"read_avro({p})",
    "xlsx": lambda p: f"read_xlsx({p})",
    "xls": lambda p: f"read_xlsx({p})",
    "xlsm": lambda p: f"read_xlsx({p})",
}
SPATIAL = {"geojson", "gpkg", "shp", "gml", "kml", "tab"}  # st_read (spatial extension)
SQLITE = {"sqlite", "sqlite3", "db", "db3"}


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False, default=str))


def fail(error, hint=None, code=1):
    emit({"ok": False, "skill": SKILL, "command": "read", "error": error, "hint": hint})
    return code


def sql_str(s):
    return "'" + str(s).replace("'", "''") + "'"


def sql_path(p):
    return str(p).replace("\\", "/")


def run(cmd, timeout=120, **kw):
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, **kw)


def run_duckdb(sql, cli, timeout=300, db=None):
    argv = [cli, "-batch", "-csv", "-noheader"]
    if db:
        argv.append(db)
    return run(argv, input=sql, timeout=timeout)


def run_duckdb_json(sql, cli, timeout=300):
    """Run SQL with -json output and parse successive JSON arrays (multi-statement)."""
    p = run([cli, "-batch", "-json"], input=sql, timeout=timeout)
    out = strip_banners(p.stdout or "")
    arrays = []
    dec = json.JSONDecoder()
    i, n = 0, len(out)
    while i < n:
        while i < n and out[i] in " \t\r\n":
            i += 1
        if i >= n:
            break
        try:
            obj, j = dec.raw_decode(out, i)
            arrays.append(obj)
            i = j
        except json.JSONDecodeError:
            break
    return p, arrays


def strip_banners(stdout):
    return "\n".join(ln for ln in stdout.splitlines() if not ln.strip().startswith("--"))


def find_duckdb():
    env = os.environ.get("DUCKDB_SKILLS_CLI")
    if env and Path(env).exists():
        return str(Path(env))
    return shutil.which("duckdb") or shutil.which("duckdb.exe")


# ---------------------------------------------------------------- project state

def project_root():
    cwd = Path.cwd().resolve()
    try:
        p = run(["git", "rev-parse", "--show-toplevel"], timeout=15, cwd=str(cwd))
        if p.returncode == 0 and p.stdout.strip():
            return Path(p.stdout.strip().replace("\\", "/")).resolve()
    except Exception:
        pass
    return cwd


def project_id(root):
    basis = None
    try:
        p = run(["git", "config", "--get", "remote.origin.url"], timeout=15, cwd=str(root))
        if p.returncode == 0 and p.stdout.strip():
            url = p.stdout.strip()
            m = re.match(r"^[a-zA-Z][\w+.-]*://(?:[^/@]+@)?([^/:]+)(?::\d+)?[/:](.+?)(?:\.git)?/?$", url)
            if m:
                basis = f"{m.group(1).lower()}/{m.group(2)}"
            elif "@" in url and ":" in url.split("@", 1)[1]:
                host, _, tail = url.split("@", 2)[2].partition(":")
                basis = f"{host.lower()}/{tail.replace('.git', '').strip('/')}"
            else:
                basis = url
    except Exception:
        pass
    return hashlib.sha256((basis or str(root)).encode("utf-8")).hexdigest()[:12]


def state_paths(create=False):
    env = os.environ.get("DUCKDB_SKILLS_STATE_DIR")
    if env:
        d = Path(env)
        d.mkdir(parents=True, exist_ok=True)
        return d, d / "state.sql"
    root = project_root()
    local = root / ".duckdb-skills"
    home = Path.home() / ".duckdb-skills" / project_id(root)
    if (local / "state.sql").exists():
        return local, local / "state.sql"
    if (home / "state.sql").exists():
        return home, home / "state.sql"
    if create:
        try:
            local.mkdir(parents=True, exist_ok=True)
            return local, local / "state.sql"
        except OSError:
            home.mkdir(parents=True, exist_ok=True)
            return home, home / "state.sql"
    return local, local / "state.sql"


STATE_HEADER = """\
-- DuckDB Skills state file (managed by attach-db / read-file / install-duckdb).
-- Secrets never go here in plaintext; use getenv() placeholders, e.g.:
--   SET s3_access_key_id = getenv('AWS_ACCESS_KEY_ID');
-- Lines starting with `-- @schema:` are machine-readable metadata for the query skill.
"""


def load_state_text(sf):
    return sf.read_text(encoding="utf-8", errors="replace") if sf.exists() else ""


def upsert_lines(sf, replacements):
    text = load_state_text(sf) or STATE_HEADER
    lines = text.splitlines()
    pending = list(replacements)
    out = []
    for ln in lines:
        replaced = False
        for item in list(pending):
            pred, new_line, _ = item
            if pred(ln):
                if new_line is not None:
                    out.append(new_line)
                replaced = True
                pending.remove(item)
                break
        if not replaced:
            out.append(ln)
    if pending:
        if out and out[-1].strip():
            out.append("")
        for _, _, fallback in pending:
            out.append(fallback)
    sf.parent.mkdir(parents=True, exist_ok=True)
    sf.write_text("\n".join(out).rstrip("\n") + "\n", encoding="utf-8")


def ensure_gitignore(root, notices):
    if not (root / ".git").exists():
        try:
            p = run(["git", "rev-parse", "--is-inside-work-tree"], timeout=15, cwd=str(root))
            if p.returncode != 0 or p.stdout.strip() != "true":
                return
        except Exception:
            return
    gi = root / ".gitignore"
    current = gi.read_text(encoding="utf-8", errors="replace") if gi.exists() else ""
    if ".duckdb-skills" in current:
        return
    with gi.open("a", encoding="utf-8") as f:
        if current and not current.endswith("\n"):
            f.write("\n")
        f.write("\n# DuckDB Skills session state (contains connection config; do not commit)\n.duckdb-skills/\n")
    notices.append(f"Added `.duckdb-skills/` to {gi}")


# ---------------------------------------------------------------- format handling

def detect_format(path_str, override=None):
    """Return (format_key, is_remote). Raises ValueError on unknown formats."""
    remote = any(path_str.lower().startswith(s) for s in REMOTE_SCHEMES)
    name = path_str.split("?")[0].split("#")[0].lower()
    name = re.sub(r"\.(gz|zst|bz2|lz4|xz)$", "", name)
    ext = name.rsplit(".", 1)[-1] if "." in name else ""
    key = (override or ext).lower()
    if key in READERS or key in SPATIAL or key in SQLITE or key == "ipynb":
        return key, remote
    raise ValueError(
        f"Unsupported file extension '{ext or path_str}'. "
        f"Supported: {sorted(set(READERS) | SPATIAL | SQLITE | {'ipynb'})}. "
        "Pass an explicit --format (e.g. --format csv) if the extension is misleading.")


def sanitize_view(name):
    v = re.sub(r"[^0-9a-zA-Z_]+", "_", name).strip("_").lower()
    if not v or v[0].isdigit():
        v = "t_" + v
    return v or "t"


def parse_describe(stdout):
    """Parse DESCRIBE csv output -> [{name,type}] (2nd/3rd columns are type/kind)."""
    rows = list(csv_mod.reader(io.StringIO(strip_banners(stdout))))
    cols = []
    for r in rows:
        if len(r) >= 2 and r[0] and r[0] not in ("column_name",):
            cols.append({"name": r[0], "type": r[1]})
    return cols


# ---------------------------------------------------------------- main

def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="read_file.py", description="Explore a data file and register it in session state")
    ap.add_argument("path", help="local or remote (s3:// gs:// azure:// https://) data path; glob patterns allowed")
    ap.add_argument("--format", help="override format detection (csv/tsv/json/jsonl/parquet/avro/xlsx/geojson/sqlite/ipynb)")
    ap.add_argument("--sample", type=int, default=5, help="sample rows to return (default 5)")
    ap.add_argument("--count", choices=["auto", "always", "never"], default="auto",
                    help="COUNT(*) policy: auto = only when cheap (metadata formats / small local files)")
    ap.add_argument("--view", help="view name to register (default: sanitized file stem)")
    ap.add_argument("--no-view", action="store_true", help="do not register a view in state.sql")
    ap.add_argument("--state-dir", help="override the state directory")
    args = ap.parse_args()

    cli = find_duckdb()
    if not cli:
        return fail("DuckDB CLI not found.",
                    "Run the install-duckdb skill first: python duckdb_setup.py install-cli")

    try:
        fmt, remote = detect_format(args.path, args.format)
    except ValueError as e:
        return fail(str(e))

    if args.state_dir:
        os.environ["DUCKDB_SKILLS_STATE_DIR"] = args.state_dir
    state_dir, sf = state_paths(create=True)
    notices = []
    if not args.no_view:
        root = project_root()
        if sf.parent == root / ".duckdb-skills":
            ensure_gitignore(root, notices)

    # ---- ipynb: extract cells python-side into a cache CSV, then treat as csv
    if fmt == "ipynb":
        if remote:
            return fail("Notebook (.ipynb) exploration requires a local file; download it first.")
        nb_path = Path(args.path).expanduser()
        try:
            nb = json.loads(nb_path.read_text(encoding="utf-8", errors="replace"))
        except Exception as e:
            return fail(f"Could not parse notebook {nb_path}: {e}")
        cache_dir = state_dir / "cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_csv = cache_dir / f"{sanitize_view(nb_path.stem)}.cells.csv"
        n = 0
        with cache_csv.open("w", encoding="utf-8", newline="") as f:
            w = csv_mod.writer(f, quoting=csv_mod.QUOTE_ALL)
            w.writerow(["cell_no", "cell_type", "source", "outputs_count", "output_head"])
            for i, cell in enumerate(nb.get("cells", [])):
                src = "".join(cell.get("source", [])) if isinstance(cell.get("source"), list) else str(cell.get("source", ""))
                outs = cell.get("outputs", []) or []
                head = ""
                for o in outs:
                    txt = "".join(o.get("text", [])) if isinstance(o.get("text"), list) else str(o.get("text", ""))
                    if txt.strip():
                        head = txt.strip()[:200]
                        break
                w.writerow([i, cell.get("cell_type", ""), src, len(outs), head])
                n += 1
        args.path = str(cache_csv)
        fmt = "csv"
        notices.append(f"Extracted {n} notebook cells to {cache_csv}.")
        view_default = sanitize_view(Path(nb_path).stem) + "_cells"
    else:
        view_default = sanitize_view(Path(args.path.split("?")[0]).stem or "data")

    view_name = sanitize_view(args.view) if args.view else view_default

    lit = sql_str(args.path)
    prologue = ""
    if remote:
        prologue += "LOAD httpfs;\n"
    if fmt in SPATIAL:
        prologue += "LOAD spatial;\n"
    if fmt == "xlsx":
        prologue += "LOAD excel;\n"

    # ---- sqlite: attach as a database instead of a reader function
    if fmt in SQLITE:
        if remote:
            return fail("SQLite attach requires a local file.")
        db_path = Path(args.path).expanduser()
        if not db_path.exists():
            return fail(f"File not found: {db_path}")
        alias = sanitize_view(db_path.stem)
        sql = (prologue + f"LOAD sqlite;\nATTACH {sql_str(sql_path(db_path))} AS {alias} (TYPE SQLITE);\n"
               "SELECT schema_name, table_name, estimated_size FROM duckdb_tables() WHERE database_name = '"
               + alias + "' AND NOT internal ORDER BY 1, 2;\n"
               "SELECT table_schema, table_name, column_name, data_type FROM duckdb_columns() "
               "WHERE database_name = '" + alias + "' AND NOT internal ORDER BY 1, 2, 3;")
        p = run_duckdb(sql, cli)
        if p.returncode != 0:
            err = (p.stderr or "").strip()
            if "Could not open" in err or "not a valid" in err or "unable to open" in err.lower():
                return fail(f"Could not open SQLite file {db_path}: {err[:300]}")
            return fail(f"SQLite attach failed: {err[:400]}")
        lines = [ln for ln in (p.stdout or "").splitlines() if ln.strip() and not ln.strip().startswith("--")]
        tbl_rows = [r for r in csv_mod.reader(io.StringIO("\n".join(lines))) if len(r) == 3]
        col_rows = [r for r in csv_mod.reader(io.StringIO("\n".join(lines))) if len(r) == 4]
        tables = []
        for r in tbl_rows:
            tables.append({"name": f"{alias}.{r[0]}.{r[1]}",
                           "rows": int(r[2]) if r[2].isdigit() else None,
                           "columns": [{"name": c[2], "type": c[3]} for c in col_rows if (c[0], c[1]) == (r[0], r[1])]})
        attach_line = f"ATTACH {sql_str(sql_path(db_path))} AS {alias} (TYPE SQLITE);"
        schema_meta = json.dumps({"source": str(db_path), "kind": "sqlite", "alias": alias,
                                  "tables": tables}, ensure_ascii=True)
        upsert_lines(sf, [
            (lambda ln: bool(re.match(rf"^\s*ATTACH\s+{re.escape(sql_str(sql_path(db_path)))}\b", ln, re.IGNORECASE)),
             attach_line, attach_line),
            (lambda ln: ln.strip().startswith("-- @schema:") and f'"source": "{sql_path(db_path)}"' in ln,
             f"-- @schema: {schema_meta}", f"-- @schema: {schema_meta}"),
        ])
        notices.append(f"SQLite database attached as alias '{alias}' in {sf}.")
        emit({"ok": True, "skill": SKILL, "command": "read",
              "data": {"source": str(db_path), "format": "sqlite", "kind": "database",
                       "alias": alias, "tables": tables, "state_file": str(sf)},
              "notices": notices})
        return 0

    # ---- generic reader-function formats
    reader = READERS[fmt](lit) if fmt in READERS else f"st_read({lit})"
    t0 = time.time()
    p = run_duckdb(prologue + f"DESCRIBE SELECT * FROM {reader};", cli)
    if p.returncode != 0:
        err = (p.stderr or "").strip()
        if "httpfs" in err or ("LOAD" in err and remote):
            return fail(f"Failed to load httpfs for remote path: {err[:300]}",
                        "Network unavailable? Install the extension once while online: "
                        "python duckdb_setup.py extension install httpfs")
        if "not found" in err.lower() or "no files found" in err.lower():
            return fail(f"File not found or unreadable: {args.path}",
                        "Verify the path/URL; for a different format try --format.")
        return fail(f"DuckDB failed to read the file: {err[:400]}",
                    "Try --format with an explicit format, or another parser (e.g. read_json_auto).")
    columns = parse_describe(p.stdout)

    p2, arrays = run_duckdb_json(prologue + f"SELECT * FROM {reader} LIMIT {max(0, args.sample)};", cli)
    sample_rows = arrays[0] if arrays else []
    if p2.returncode != 0:
        return fail(f"Sampling failed: {(p2.stderr or '').strip()[:300]}")

    rows_count = None
    if args.count != "never":
        cheap = fmt in ("parquet", "pq", "avro") or (
            not remote and Path(args.path).exists() and Path(args.path).stat().st_size <= COUNT_LOCAL_MAX_BYTES)
        if args.count == "always" or cheap:
            pc = run_duckdb(prologue + f"SELECT count(*) FROM {reader};", cli, timeout=600)
            if pc.returncode == 0:
                out = [ln for ln in (pc.stdout or "").splitlines() if ln.strip() and not ln.strip().startswith("--")]
                if out and out[0].isdigit():
                    rows_count = int(out[0])

    state_registered = None
    if not args.no_view:
        view_line = f"CREATE OR REPLACE VIEW {view_name} AS SELECT * FROM {reader};"
        schema_meta = json.dumps({"source": args.path, "view": view_name,
                                  "columns": columns, "rows": rows_count}, ensure_ascii=True)

        def pred_view(ln):
            return bool(re.match(rf"^\s*CREATE( OR REPLACE)?\s+(TEMP\s+)?VIEW\s+{re.escape(view_name)}\b", ln, re.IGNORECASE))

        def pred_schema(ln):
            return ln.strip().startswith("-- @schema:") and f'"view": "{view_name}"' in ln

        prelude_lines = []
        state_text = load_state_text(sf)
        if remote and not re.search(r"^\s*LOAD\s+httpfs\s*;", state_text, re.IGNORECASE | re.MULTILINE):
            prelude_lines.append("LOAD httpfs;")
        if fmt in SPATIAL and not re.search(r"^\s*LOAD\s+spatial\s*;", state_text, re.IGNORECASE | re.MULTILINE):
            prelude_lines.append("LOAD spatial;")
        if fmt == "xlsx" and not re.search(r"^\s*LOAD\s+excel\s*;", state_text, re.IGNORECASE | re.MULTILINE):
            prelude_lines.append("LOAD excel;")
        if prelude_lines:
            with sf.open("a", encoding="utf-8") as f:
                f.write("\n".join(prelude_lines) + "\n")
        upsert_lines(sf, [
            (pred_view, view_line, view_line),
            (pred_schema, f"-- @schema: {schema_meta}", f"-- @schema: {schema_meta}"),
        ])
        state_registered = str(sf)
        notices.append(f"View '{view_name}' registered in {sf}; query it as: FROM {view_name} SELECT ...;")

    numeric = next((c["name"] for c in columns if c["type"].upper() in
                    ("INTEGER", "BIGINT", "DOUBLE", "FLOAT", "DECIMAL", "HUGEINT", "SMALLINT", "TINYINT", "REAL")), None)
    suggested = [f"FROM {view_name} SELECT * LIMIT 20;"]
    if numeric:
        suggested.append(f"FROM {view_name} SELECT count(*) AS n, sum({numeric}) AS total_{numeric.lower()};")
    if len(columns) >= 2:
        suggested.append(f"FROM {view_name} SELECT {columns[0]['name']}, count(*) AS n GROUP BY ALL ORDER BY n DESC LIMIT 10;")

    emit({"ok": True, "skill": SKILL, "command": "read",
          "data": {"source": args.path, "format": fmt, "reader": reader.split("(")[0],
                   "remote": remote, "view": None if args.no_view else view_name,
                   "rows": rows_count, "columns": columns, "sample_rows": sample_rows,
                   "suggested_queries": suggested, "state_file": state_registered,
                   "duration_ms": int((time.time() - t0) * 1000)},
          "notices": notices + (["Row count skipped (large file / remote); use --count always to force."]
                                if rows_count is None and args.count == "auto" else [])})
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.TimeoutExpired:
        sys.exit(fail("A DuckDB invocation timed out (use --count never or a smaller file)."))
    except KeyboardInterrupt:
        sys.exit(fail("Interrupted."))
    except Exception as e:  # noqa: BLE001
        sys.exit(fail(f"{type(e).__name__}: {e}"))
