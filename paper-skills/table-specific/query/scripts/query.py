#!/usr/bin/env python3
"""query skill script — SQL execution against the DuckDB session state.

Subcommands:
  exec    Run SQL (session mode via .duckdb-skills/state.sql, or ad-hoc in-memory).
  export  Write query results to CSV / Parquet / JSON.
  state   Show the resolved state file: attachments, schema metadata, loaded extensions.

Safety model (secure by default):
  * Read-only by default: INSERT/UPDATE/DELETE/MERGE/DROP/ALTER/TRUNCATE/... are
    blocked unless --write-mode is passed.
  * --dry-run wraps the statement in BEGIN ... ROLLBACK so writes can be
    previewed (with --preview-sql) before being committed for real.
  * `{{env("NAME")}}` and $ENV_NAME placeholders are resolved from the
    environment at run time; state.sql never stores plaintext secrets.

Output: a single JSON envelope on stdout.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SKILL = "query"
AGG_RE = re.compile(
    r"\b(LIMIT|TOP\s+\d+|GROUP\s+BY|ORDER\s+BY|SAMPLE|DISTINCT|QUALIFY|count\s*\(|sum\s*\(|avg\s*\(|"
    r"min\s*\(|max\s*\(|median\s*\(|approx_count\s*\(|histogram\s*\(|unnest\s*\()", re.IGNORECASE)
FILE_REF_RE = re.compile(
    r"(read_csv|read_json|read_parquet|read_avro|read_xlsx|st_read|read_iceberg|sqlite_scan)\s*\(|"
    r"['\"][^'\"]+\.(csv|tsv|json|jsonl|ndjson|parquet|pq|avro|xlsx|ipynb|duckdb|sqlite3?|db3?)['\"]|"
    r"\b(https?|s3|gs|azure|r2)://", re.IGNORECASE)
REMOTE_RE = re.compile(r"\b(https?|s3|gs|azure|r2)://", re.IGNORECASE)
# statements blocked in read-only mode, matched at the start of each statement
BLOCKED_STARTERS = ("INSERT", "UPDATE", "DELETE", "MERGE", "DROP", "ALTER", "TRUNCATE",
                    "VACUUM", "ATTACH", "DETACH")
# CREATE sub-forms allowed in read-only mode (session-scoped, nothing persisted)
CREATE_ALLOWED = re.compile(
    r"^CREATE\s+(OR\s+REPLACE\s+)?(TEMP|TEMPORARY|MACRO|SECRET|FUNCTION)", re.IGNORECASE)


# ---------------------------------------------------------------- helpers

def emit(obj):
    print(json.dumps(obj, ensure_ascii=False, default=str))


def fail(command, error, hint=None, code=1, notices=None):
    emit({"ok": False, "skill": SKILL, "command": command, "error": error,
          "hint": hint, "notices": notices or []})
    return code


def sql_str(s):
    return "'" + str(s).replace("'", "''") + "'"


def sql_path(p):
    return str(p).replace("\\", "/")


def run(cmd, timeout=120, **kw):
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, **kw)


def find_duckdb():
    env = os.environ.get("DUCKDB_SKILLS_CLI")
    if env and Path(env).exists():
        return str(Path(env))
    return shutil.which("duckdb") or shutil.which("duckdb.exe")


# ---------------------------------------------------------------- state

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
    import hashlib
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


def state_paths():
    env = os.environ.get("DUCKDB_SKILLS_STATE_DIR")
    if env:
        d = Path(env)
        return d, d / "state.sql"
    root = project_root()
    local = root / ".duckdb-skills" / "state.sql"
    home = Path.home() / ".duckdb-skills" / project_id(root) / "state.sql"
    if local.exists():
        return local.parent, local
    if home.exists():
        return home.parent, home
    return local.parent, local


def load_state_text(sf):
    return sf.read_text(encoding="utf-8", errors="replace") if sf.exists() else ""


ATTACH_RE = re.compile(r"^\s*ATTACH\s+'([^']*)'(?:\s+AS\s+(\w+))?\s*(\(.*?\))?\s*;", re.IGNORECASE)


def parse_state(text):
    attachments, schemas, loads = [], [], []
    for ln in text.splitlines():
        s = ln.strip()
        m = ATTACH_RE.match(ln)
        if m:
            attachments.append({"path": m.group(1), "alias": m.group(2) or "",
                                "read_only": bool(m.group(3) and "READ_ONLY" in m.group(3).upper())})
            continue
        m2 = re.match(r"^LOAD\s+(\w+)\s*;", s, re.IGNORECASE)
        if m2:
            loads.append(m2.group(1))
            continue
        if s.startswith("-- @schema:"):
            try:
                schemas.append(json.loads(s[len("-- @schema:"):].strip()))
            except json.JSONDecodeError:
                pass
    return {"attachments": attachments, "schemas": schemas, "loads": loads}


def collect_schema_rows(parsed):
    """Flatten @schema metadata into [{name, rows}] covering tables and views."""
    out = []
    for meta in parsed["schemas"]:
        if "tables" in meta:  # attach-db style
            for t in meta["tables"]:
                if t.get("rows") is not None:
                    out.append({"name": t["name"], "rows": t["rows"]})
        elif "view" in meta:  # read-file style
            if meta.get("rows") is not None:
                out.append({"name": meta["view"], "rows": meta["rows"]})
    return out


# ---------------------------------------------------------------- placeholders & guard

ENV_CALL_RE = re.compile(r'\{\{\s*env\(\s*["\']([A-Za-z_][A-Za-z0-9_]*)["\']\s*\)\s*\}\}')
ENV_DOLLAR_RE = re.compile(r"\$ENV_([A-Z][A-Z0-9_]*)")


def resolve_placeholders(text, command):
    missing = []

    def sub_call(m):
        name = m.group(1)
        v = os.environ.get(name)
        if v is None:
            missing.append(name)
        return sql_str(v) if v is not None else "NULL"

    def sub_dollar(m):
        name = m.group(1)
        v = os.environ.get(name)
        if v is None:
            missing.append(name)
        return v if v is not None else ""

    text = ENV_CALL_RE.sub(sub_call, text)
    text = ENV_DOLLAR_RE.sub(sub_dollar, text)
    if missing:
        raise MissingEnvVars(sorted(set(missing)), command)
    return text


class MissingEnvVars(Exception):
    def __init__(self, names, command):
        self.names = names
        self.command = command
        super().__init__("missing env vars: " + ", ".join(names))


def split_statements(sql):
    """Split a SQL script on ';' outside single/double quotes and -- comments."""
    stmts, buf, i, n = [], [], 0, len(sql)
    in_single = in_double = in_comment = False
    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""
        if in_comment:
            if ch == "\n":
                in_comment = False
                buf.append(ch)
            i += 1
            continue
        if not in_single and not in_double and ch == "-" and nxt == "-":
            in_comment = True
            i += 2
            continue
        if not in_double and ch == "'" and (i + 1 < n and sql[i - 1] != "\\"):
            if in_single and nxt == "'":  # escaped ''
                buf.append("''")
                i += 2
                continue
            in_single = not in_single
        elif not in_single and ch == '"':
            in_double = not in_double
        elif ch == ";" and not in_single and not in_double:
            stmts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    if "".join(buf).strip():
        stmts.append("".join(buf))
    return [s.strip() for s in stmts if s.strip()]


def check_read_only(sql):
    """Return list of blocked statements (empty = safe)."""
    blocked = []
    for stmt in split_statements(sql):
        head = re.sub(r"^\s*--.*$", "", stmt.strip(), flags=re.MULTILINE).strip()
        head = re.sub(r"^\(|\)$", "", head)
        kw = re.match(r"([A-Za-z]+)", head)
        if not kw:
            continue
        first = kw.group(1).upper()
        if first in BLOCKED_STARTERS:
            blocked.append(first + ": " + head[:80])
        elif first == "CREATE" and not CREATE_ALLOWED.match(head):
            blocked.append("CREATE: " + head[:80])
        elif first == "COPY":
            if re.search(r"\bTO\b", head, re.IGNORECASE):
                continue  # COPY ... TO exports data; allowed (use the export subcommand)
            if re.match(r"^COPY\s+\(", head, re.IGNORECASE):
                continue  # COPY (SELECT ...) TO ... export form
    return blocked


# ---------------------------------------------------------------- duckdb runner

def strip_banners(out):
    return "\n".join(ln for ln in (out or "").splitlines() if not ln.strip().startswith("--"))


def parse_json_arrays(out):
    arrays = []
    dec = json.JSONDecoder()
    s = strip_banners(out)
    i, n = 0, len(s)
    while i < n:
        while i < n and s[i] in " \t\r\n":
            i += 1
        if i >= n:
            break
        try:
            obj, j = dec.raw_decode(s, i)
            arrays.append(obj)
            i = j
        except json.JSONDecodeError:
            break
    return arrays


def classify_error(err):
    e = err.lower()
    if "read-only mode" in e or "readonly" in e:
        return ("Target database is attached in read-only mode. Re-attach with the attach-db "
                "skill using --read-write, then re-run with --write-mode.")
    if "lock" in e and ("file" in e or "conflict" in e):
        return "The database file is locked by another DuckDB process. Close it or retry shortly."
    if "parser error" in e or "syntax error" in e:
        return ("SQL syntax error. Prefer DuckDB Friendly SQL (FROM-first, GROUP BY ALL) and check the "
                "duckdb-docs skill for the exact syntax.")
    if "not a valid duckdb database file" in e:
        return "The file is not a DuckDB database; explore raw files with the read-file skill."
    if "httpfs" in e or "connection" in e or "socket" in e:
        return "Remote access failed. Check network/credentials (SET s3_... = getenv('...')), or cache data locally."
    if "catalog error" in e and "does not exist" in e:
        return "Object not found. Run `python query.py state` to list attached databases, views and tables."
    return None


def execute(cli, sql, state_file=None, db=None, out_fmt="-json", timeout=120):
    argv = [cli, "-batch"]
    if db:
        argv.append(sql_path(db))
    if state_file:
        argv += ["-init", sql_path(state_file)]
    if out_fmt:
        argv.append(out_fmt)
    p = subprocess.run(argv, input=sql, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return p


# ---------------------------------------------------------------- commands

def cmd_state(args):
    sd, sf = state_paths()
    text = load_state_text(sf)
    parsed = parse_state(text)
    mode = "session" if text.strip() else "ad-hoc (no state file yet; use attach-db or read-file to create one)"
    emit({"ok": True, "skill": SKILL, "command": "state",
          "data": {"state_file": str(sf), "exists": sf.exists(),
                   "project_id": project_id(project_root()),
                   "mode": mode,
                   "attachments": parsed["attachments"],
                   "loaded_extensions": parsed["loads"],
                   "schemas": parsed["schemas"],
                   "sources": collect_schema_rows(parsed)},
          "notices": [] if text.strip() else ["No state file: queries run in ad-hoc mode against an in-memory database."]})
    return 0


def cmd_exec(args):
    cli = find_duckdb()
    if not cli:
        return fail("exec", "DuckDB CLI not found.",
                    "Run the install-duckdb skill first: python duckdb_setup.py install-cli")
    if args.file:
        sql = Path(args.file).expanduser().read_text(encoding="utf-8", errors="replace")
    else:
        sql = args.sql or ""

    sd, sf = state_paths()
    use_state = bool(not args.no_state and not args.db and load_state_text(sf).strip())
    parsed = parse_state(load_state_text(sf)) if use_state else {"attachments": [], "schemas": [], "loads": []}
    file_ref = bool(FILE_REF_RE.search(sql))
    mode = ("ad-hoc" if not use_state else
            ("session+file (attached DBs plus direct file reads)" if file_ref else "session"))

    notices = []
    if REMOTE_RE.search(sql) and not any(l == "httpfs" for l in parsed["loads"]):
        sql = "LOAD httpfs;\n" + sql
        notices.append("Prepended LOAD httpfs; for remote paths.")

    # read-only guard
    if not args.write_mode and not args.dry_run:
        blocked = check_read_only(sql)
        if blocked:
            return fail("exec",
                        "Blocked write statement(s) while read-only mode is on:\n  " + "\n  ".join(blocked),
                        "Rerun with --write-mode (after user confirmation), or preview first with --dry-run.",
                        code=2, notices=notices)

    # placeholder resolution (state text is resolved into a temp copy, never rewritten)
    tmp = None
    init_file = sf if use_state else None
    try:
        if use_state:
            resolved_state = resolve_placeholders(load_state_text(sf), "exec")
            if resolved_state != load_state_text(sf):
                tmp = tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="utf-8")
                tmp.write(resolved_state)
                tmp.close()
                init_file = Path(tmp.name)
        sql = resolve_placeholders(sql, "exec")
    except MissingEnvVars as e:
        return fail(e.command, "Missing environment variable(s) for state/secrets: " + ", ".join(e.names),
                    "Set the variables (e.g. AWS_SECRET_ACCESS_KEY) or update state.sql to use getenv('NAME').")

    # large-source advisory (Plan & Confirm input, non-blocking)
    threshold = int(os.environ.get("DUCKDB_SKILLS_SCAN_THRESHOLD", "1000000"))
    big = [s for s in collect_schema_rows(parsed) if (s["rows"] or 0) > threshold]
    if big and not AGG_RE.search(sql):
        names = ", ".join(f"{s['name']} (~{s['rows']:,} rows)" for s in big)
        notices.append(f"Large source without LIMIT/aggregation: {names}. Consider adding LIMIT, "
                       "WHERE filters, or an aggregate; confirm intent with the user before running.")

    if args.dry_run:
        preview = (args.preview_sql or "").strip().rstrip(";")
        wrapped = ["BEGIN TRANSACTION;", sql.rstrip().rstrip(";") + ";"]
        if preview:
            wrapped.append(preview + ";")
        wrapped.append("ROLLBACK;")
        sql = "\n".join(wrapped)
        notices.append("Dry-run: statements executed inside a transaction and rolled back; "
                       "nothing was persisted. Re-run with --write-mode to apply for real.")

    out_fmt = {"json": "-json", "csv": "-csv", "markdown": "-markdown", "table": "-box"}.get(args.format, "-json")
    t0 = time.time()
    try:
        p = execute(cli, sql, state_file=init_file, db=args.db, out_fmt=out_fmt, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        return fail("exec", f"Query timed out after {args.timeout}s.",
                    "Add filters/aggregation, raise --timeout, or check remote data locality.", notices=notices)
    dur = int((time.time() - t0) * 1000)
    if tmp:
        os.unlink(tmp.name)

    if p.returncode != 0:
        err = (p.stderr or "").strip() or (p.stdout or "").strip()
        return fail("exec", err[-1500:], classify_error(err), notices=notices)

    data = {"mode": mode, "state_file": str(sf) if use_state else None,
            "duration_ms": dur, "results": [], "row_count": 0, "truncated": False}
    if args.format == "json" or out_fmt == "-json":
        results, total, truncated = [], 0, False
        for arr in parse_json_arrays(p.stdout):
            if isinstance(arr, list):
                cut = arr[: args.max_rows]
                if len(cut) < len(arr):
                    truncated = True
                total += len(cut)
                results.append({"columns": list(cut[0].keys()) if cut else [], "rows": cut})
        data["results"] = results
        data["row_count"] = total
        data["truncated"] = truncated
        if truncated:
            notices.append(f"Output truncated to {args.max_rows} rows per result set; refine the query or use the export subcommand.")
    else:
        data["raw_output"] = strip_banners(p.stdout)
    if dur > 5000:
        notices.append(f"Query took {dur/1000:.1f}s (>5s target). Consider filters, aggregation, or Parquet for repeated scans.")
    emit({"ok": True, "skill": SKILL, "command": "exec", "data": data, "notices": notices})
    return 0


def cmd_export(args):
    cli = find_duckdb()
    if not cli:
        return fail("export", "DuckDB CLI not found.",
                    "Run the install-duckdb skill first: python duckdb_setup.py install-cli")
    target = Path(args.to).expanduser()
    if target.exists() and not args.force:
        return fail("export", f"Target file already exists: {target}",
                    "Pass --force to overwrite, or choose another --to path.", code=2)
    if target.parent and not target.parent.exists():
        return fail("export", f"Target directory does not exist: {target.parent}")
    fmt_map = {
        "parquet": "(FORMAT PARQUET, COMPRESSION zstd)",
        "csv": "(FORMAT CSV, HEADER)",
        "json": "(FORMAT JSON, ARRAY true)",
    }
    opts = fmt_map[args.format] + (", " + args.option if args.option else "")
    sql = f"COPY ({args.sql.rstrip().rstrip(';')}) TO {sql_str(sql_path(target))} {opts};"

    sd, sf = state_paths()
    use_state = bool(not args.no_state and load_state_text(sf).strip())
    notices = []
    try:
        sql = resolve_placeholders(sql, "export")
        init_file = sf
        if use_state:
            resolved = resolve_placeholders(load_state_text(sf), "export")
            if resolved != load_state_text(sf):
                t = tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="utf-8")
                t.write(resolved)
                t.close()
                init_file = Path(t.name)
    except MissingEnvVars as e:
        return fail("export", "Missing environment variable(s): " + ", ".join(e.names),
                    "Set them or switch state.sql to getenv('NAME') placeholders.")

    t0 = time.time()
    try:
        p = execute(cli, sql, state_file=init_file if use_state else None,
                    out_fmt="-csv", timeout=args.timeout)
    except subprocess.TimeoutExpired:
        return fail("export", f"Export timed out after {args.timeout}s.", notices=notices)
    dur = int((time.time() - t0) * 1000)
    if p.returncode != 0:
        err = (p.stderr or "").strip()
        return fail("export", err[-1500:], classify_error(err), notices=notices)
    size = target.stat().st_size if target.exists() else 0
    emit({"ok": True, "skill": SKILL, "command": "export",
          "data": {"to": str(target), "format": args.format, "bytes": size,
                   "duration_ms": dur, "state_file": str(sf) if use_state else None},
          "notices": notices})
    return 0


# ---------------------------------------------------------------- main

def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="query.py", description="Execute SQL through the DuckDB session state")
    sub = ap.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("exec", help="run SQL")
    e.add_argument("sql", nargs="?", help="SQL text (or use --file)")
    e.add_argument("--file", help="read SQL from a file")
    e.add_argument("--format", choices=["json", "csv", "markdown", "table"], default="json")
    e.add_argument("--max-rows", type=int, default=500)
    e.add_argument("--write-mode", action="store_true",
                   help="allow INSERT/UPDATE/DELETE/DDL (default: read-only)")
    e.add_argument("--dry-run", action="store_true",
                   help="run inside BEGIN...ROLLBACK to preview effects of writes")
    e.add_argument("--preview-sql", help="SELECT(s) showing affected rows during --dry-run")
    e.add_argument("--no-state", action="store_true", help="ignore state.sql; run against a fresh in-memory DB")
    e.add_argument("--db", help="open this .duckdb file directly instead of state.sql")
    e.add_argument("--timeout", type=int, default=120)
    e.set_defaults(func=cmd_exec)

    x = sub.add_parser("export", help="export query results to CSV/Parquet/JSON")
    x.add_argument("sql", help="SELECT query to export")
    x.add_argument("--to", required=True, help="output file path")
    x.add_argument("--format", choices=["parquet", "csv", "json"], default="parquet")
    x.add_argument("--option", help="extra COPY options, e.g. \"PARTITION_BY (year)\"")
    x.add_argument("--force", action="store_true", help="overwrite existing output")
    x.add_argument("--no-state", action="store_true")
    x.add_argument("--timeout", type=int, default=600)
    x.set_defaults(func=cmd_export)

    s = sub.add_parser("state", help="show resolved session state")
    s.set_defaults(func=cmd_state)

    args = ap.parse_args()
    try:
        return args.func(args)
    except subprocess.TimeoutExpired:
        return fail(args.cmd, "A DuckDB invocation timed out.")
    except KeyboardInterrupt:
        return fail(args.cmd, "Interrupted.")
    except Exception as ex:  # noqa: BLE001
        return fail(args.cmd, f"{type(ex).__name__}: {ex}")


if __name__ == "__main__":
    sys.exit(main())
