"""Web dashboard: a small JSON API over the database plus one static page. Standard library only."""
import json
import sqlite3
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import db, report
from .cli import fetch_source
from .match import build_match_scorer, load_profile
from .sources import JOB_SOURCES

STATIC_DIR = Path(__file__).parent / "static"
MAX_SQL_ROWS = 200


def _rows(cursor):
    return [dict(r) for r in cursor]


def get_summary(con):
    one = lambda q: con.execute(q).fetchone()[0]
    last = con.execute("SELECT MAX(started_at) FROM runs WHERE error IS NULL").fetchone()[0]
    return {
        "postings": one("SELECT COUNT(*) FROM jobs"),
        "unique_jobs": one("SELECT COUNT(*) FROM v_unique_jobs"),
        "companies": one("SELECT COUNT(DISTINCT company_id) FROM jobs"),
        "good_matches": one("SELECT COUNT(*) FROM v_unique_jobs WHERE match_score >= 40"),
        "skills_tracked": one("SELECT COUNT(*) FROM tags"),
        "last_fetch": last,
        "sources": list(JOB_SOURCES),
    }


def search_matches(con, query="", min_score=0, limit=50):
    like = f"%{query.strip()}%"
    return _rows(con.execute(
        """
        SELECT u.title, c.name AS company, u.location, u.remote, u.url, u.source,
               u.match_score, u.salary_min, u.salary_max, u.posted_at
        FROM v_unique_jobs u JOIN companies c ON c.id = u.company_id
        WHERE u.match_score >= ? AND (u.title LIKE ? OR c.name LIKE ?)
        ORDER BY u.match_score DESC, u.posted_at DESC
        LIMIT ?
        """,
        (min_score, like, like, limit),
    ))


def run_readonly_query(db_path, sql):
    """Run one SELECT against a read-only connection. Anything that writes fails at the SQLite level."""
    if not sql.lstrip().lower().startswith(("select", "with")):
        raise ValueError("only SELECT queries are allowed here")
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        started = time.perf_counter()
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description or []]
        rows = [list(r) for r in cur.fetchmany(MAX_SQL_ROWS)]
        return {"columns": cols, "rows": rows, "ms": round((time.perf_counter() - started) * 1000, 1)}
    finally:
        con.close()


class DashboardHandler(BaseHTTPRequestHandler):
    db_path = "job_market.db"
    profile_path = "profile.toml"

    # -- plumbing ---------------------------------------------------------
    def log_message(self, fmt, *args):  # one compact line per request
        pass

    def _log(self, text):
        print(f"{datetime.now():%H:%M:%S}  {text}", flush=True)

    def _send(self, status, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    # -- routes -------------------------------------------------------------
    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[-1] for k, v in parse_qs(url.query).items()}
        t0 = time.perf_counter()
        con = db.connect(self.db_path)
        try:
            if url.path in ("/", "/index.html"):
                return self._send(200, (STATIC_DIR / "dashboard.html").read_bytes(), "text/html; charset=utf-8")
            if url.path == "/api/summary":
                body = get_summary(con)
            elif url.path == "/api/matches":
                body = search_matches(con, q.get("q", ""), float(q.get("min", 0)), int(q.get("limit", 50)))
            elif url.path == "/api/trends":
                body = _rows(con.execute("SELECT tag, last_7d, weekly_avg_prev, change FROM v_tag_trend "
                                         "ORDER BY last_7d DESC LIMIT ?", (int(q.get("limit", 10)),)))
            elif url.path == "/api/companies":
                body = _rows(report.get_top_companies(con, int(q.get("limit", 8))))
            elif url.path == "/api/profile":
                body = load_profile(self.profile_path)
            elif url.path == "/api/digest":
                since = con.execute("SELECT datetime('now', '-24 hours')").fetchone()[0]
                body = {"markdown": report.render_digest_markdown(con, since)}
            else:
                return self._send(404, {"error": "not found"})
            self._log(f"GET  {url.path:<15} 200  {(time.perf_counter() - t0) * 1000:4.0f} ms")
            self._send(200, body)
        finally:
            con.close()

    def do_POST(self):
        url = urlparse(self.path)
        body = self._json_body()
        if url.path == "/api/fetch":
            name = body.get("source")
            if name not in JOB_SOURCES:
                return self._send(400, {"error": f"unknown source {name!r}"})
            con = db.connect(self.db_path)
            try:
                scorer = build_match_scorer(load_profile(self.profile_path))
                fetched, new = fetch_source(con, name, scorer)
                self._log(f"fetch {name:<10} fetched {fetched:4d}  new {new:4d}")
                return self._send(200, {"source": name, "fetched": fetched, "new": new})
            except Exception as e:
                self._log(f"fetch {name:<10} FAILED {e}")
                return self._send(502, {"source": name, "error": str(e)})
            finally:
                con.close()
        if url.path == "/api/sql":
            sql = body.get("sql", "")
            try:
                result = run_readonly_query(self.db_path, sql)
            except (ValueError, sqlite3.Error) as e:
                self._log(f"sql  rejected: {e}")
                return self._send(400, {"error": str(e)})
            self._log(f"sql  {len(result['rows'])} rows in {result['ms']} ms")
            return self._send(200, result)
        self._send(404, {"error": "not found"})


def make_server(db_path, profile_path, host="127.0.0.1", port=8000):
    db.connect(db_path).close()  # create the schema before the read-only SQL console needs it
    handler = type("Handler", (DashboardHandler,), {"db_path": db_path, "profile_path": profile_path})
    return ThreadingHTTPServer((host, port), handler)


def serve(db_path, profile_path, host="127.0.0.1", port=8000):
    server = make_server(db_path, profile_path, host, port)
    print(f"Dashboard running on http://{host}:{port}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
