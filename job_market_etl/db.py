import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def connect(path="job_market.db"):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((SQL_DIR / "schema.sql").read_text())
    con.executescript((SQL_DIR / "views.sql").read_text())
    return con


_SUFFIX = re.compile(r"\b(gmbh|inc|llc|ltd|limited|pvt|private|corp|co|ag|bv|sa|plc)\b\.?")


def company_key(name):
    return re.sub(r"[^a-z0-9]", "", _SUFFIX.sub("", name.lower()))


def _get_or_create_company_id(con, name):
    key = company_key(name) or name.lower()
    con.execute("INSERT OR IGNORE INTO companies(name, key) VALUES (?, ?)", (name, key))
    return con.execute("SELECT id FROM companies WHERE key = ?", (key,)).fetchone()[0]


def _get_or_create_id(con, table, name):
    con.execute(f"INSERT OR IGNORE INTO {table}(name) VALUES (?)", (name,))
    return con.execute(f"SELECT id FROM {table} WHERE name = ?", (name,)).fetchone()[0]


def upsert_jobs(con, jobs, scorer=None):
    """Insert new jobs, refresh last_seen on known ones. Returns ids of newly inserted rows."""
    ts = utc_now()
    new_ids = []
    with con:
        for job in jobs:
            company_id = _get_or_create_company_id(con, job.company)
            score = scorer(job) if scorer else None
            row = con.execute("SELECT id FROM jobs WHERE source = ? AND source_id = ?",
                              (job.source, job.source_id)).fetchone()
            if row:
                con.execute("UPDATE jobs SET last_seen = ?, match_score = ? WHERE id = ?", (ts, score, row[0]))
                continue
            job_id = con.execute(
                """
                INSERT INTO jobs (source, source_id, fingerprint, title, company_id, location, remote,
                                  salary_min, salary_max, url, description, posted_at,
                                  first_seen, last_seen, match_score)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (job.source, job.source_id, job.fingerprint, job.title, company_id, job.location,
                 int(job.remote), job.salary_min, job.salary_max, job.url, job.description,
                 job.posted_at, ts, ts, score),
            ).lastrowid
            new_ids.append(job_id)
            for tag in set(job.tags):
                con.execute("INSERT OR IGNORE INTO job_tags VALUES (?, ?)", (job_id, _get_or_create_id(con, "tags", tag)))
    return new_ids


def record_run(con, source, fetched, inserted, error=None):
    with con:
        con.execute(
            "INSERT INTO runs (started_at, source, fetched, inserted, error) VALUES (?,?,?,?,?)",
            (utc_now(), source, fetched, inserted, error),
        )


def prune_stale_jobs(con, days=60):
    """Drop postings not seen on any board for `days` days."""
    with con:
        cur = con.execute("DELETE FROM jobs WHERE last_seen < datetime('now', ?)", (f"-{days} days",))
    return cur.rowcount
