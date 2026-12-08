from job_market_etl import db
from job_market_etl.sources import remoteok, remotive


def load_fixtures(con, fixture):
    jobs = list(remoteok.parse_listings(fixture("remoteok.json"))) + list(remotive.parse_listings(fixture("remotive.json")))
    return db.upsert_jobs(con, jobs, scorer=lambda j: 50.0)


def test_insert_then_rerun_is_idempotent(con, fixture):
    assert len(load_fixtures(con, fixture)) == 3
    assert load_fixtures(con, fixture) == []
    assert con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 3


def test_cross_board_duplicates_collapse(con, fixture):
    load_fixtures(con, fixture)
    assert con.execute("SELECT COUNT(*) FROM v_unique_jobs").fetchone()[0] == 2


def test_tags_are_linked(con, fixture):
    load_fixtures(con, fixture)
    tags = {r[0] for r in con.execute(
        "SELECT t.name FROM tags t JOIN job_tags jt ON jt.tag_id = t.id")}
    assert {"python", "sql", "selenium", "go"} <= tags


def test_prune_removes_stale(con, fixture):
    load_fixtures(con, fixture)
    con.execute("UPDATE jobs SET last_seen = datetime('now', '-90 days') WHERE source = 'remoteok'")
    assert db.prune_stale_jobs(con, days=60) == 2


def test_company_names_normalised():
    assert db.company_key("United Media") == db.company_key("Unitedmedia GmbH") == "unitedmedia"
