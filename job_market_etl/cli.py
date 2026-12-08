import argparse
import logging
import sys
from pathlib import Path

from . import db, notify, report
from .match import load_profile, build_match_scorer
from .sources import JOB_SOURCES

log = logging.getLogger("job_market_etl")


def run_fetch(args):
    con = db.connect(args.db)
    scorer = build_match_scorer(load_profile(args.profile))
    total_new = 0
    for name in args.sources or JOB_SOURCES:
        try:
            jobs = JOB_SOURCES[name]()
            new = db.upsert_jobs(con, jobs, scorer)
            db.record_run(con, name, len(jobs), len(new))
            total_new += len(new)
            log.info("%-10s fetched %4d  new %3d", name, len(jobs), len(new))
        except Exception as e:  # one broken board shouldn't stop the others
            db.record_run(con, name, 0, 0, repr(e))
            log.warning("%s failed: %s", name, e)
    removed = db.prune_stale_jobs(con, args.keep_days)
    log.info("done: %d new, %d expired", total_new, removed)


def run_digest(args):
    con = db.connect(args.db)
    since = con.execute("SELECT datetime('now', ?)", (f"-{args.hours} hours",)).fetchone()[0]
    md = report.render_digest_markdown(con, since)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    if args.send:
        sent = notify.send_email("Job digest", md) | notify.send_telegram(md)
        log.info("digest sent" if sent else "no delivery channel configured")
    if not args.out:
        print(md)


def run_query(args):
    con = db.connect(args.db)
    rows = con.execute(args.query).fetchall()
    if rows:
        print("\t".join(rows[0].keys()))
    for r in rows:
        print("\t".join("" if v is None else str(v) for v in r))


def run_health_check(args):
    for r in report.get_source_health(db.connect(args.db)):
        print(f"{r['source']:<10} runs={r['runs']:<3} failures={r['failures']:<3} "
              f"inserted={r['inserted']:<5} last={r['last_run']}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="job-market-etl", description="Collect job postings into SQLite and get a daily digest.")
    p.add_argument("--db", default="job_market.db")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch", help="pull new postings from all sources")
    f.add_argument("--profile", default="profile.toml")
    f.add_argument("--sources", nargs="*", choices=list(JOB_SOURCES))
    f.add_argument("--keep-days", type=int, default=60)
    f.set_defaults(func=run_fetch)

    d = sub.add_parser("digest", help="build the markdown digest")
    d.add_argument("--hours", type=int, default=24)
    d.add_argument("--out")
    d.add_argument("--send", action="store_true", help="email / telegram if configured")
    d.set_defaults(func=run_digest)

    q = sub.add_parser("sql", help="run an ad-hoc query against the database")
    q.add_argument("query")
    q.set_defaults(func=run_query)

    h = sub.add_parser("health", help="per-source run stats for the last week")
    h.set_defaults(func=run_health_check)

    args = p.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(message)s")
    args.func(args)


if __name__ == "__main__":
    sys.exit(main())
