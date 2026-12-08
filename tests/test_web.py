import json
import threading
import urllib.error
import urllib.request

import pytest

from job_market_etl import db, web
from job_market_etl.sources import remoteok, remotive


@pytest.fixture
def server(tmp_path, fixture):
    path = tmp_path / "jobs.db"
    con = db.connect(path)
    jobs = list(remoteok.parse_listings(fixture("remoteok.json"))) + list(remotive.parse_listings(fixture("remotive.json")))
    db.upsert_jobs(con, jobs, scorer=lambda j: 55.0)
    con.close()
    srv = web.make_server(str(path), "profile.toml", port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def call(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def test_summary_counts_unique_jobs(server):
    s = call(server + "/api/summary")
    assert s["postings"] == 3
    assert s["unique_jobs"] == 2
    assert s["good_matches"] == 2


def test_matches_can_be_searched(server):
    rows = call(server + "/api/matches?min=40")
    assert len(rows) == 2
    assert call(server + "/api/matches?q=no-such-role") == []


def test_sql_console_runs_selects(server):
    r = call(server + "/api/sql", {"sql": "SELECT COUNT(*) AS n FROM jobs"})
    assert r["columns"] == ["n"] and r["rows"] == [[3]]


@pytest.mark.parametrize("sql", ["DELETE FROM jobs", "WITH x AS (SELECT 1) DELETE FROM jobs"])
def test_sql_console_cannot_write(server, sql):
    with pytest.raises(urllib.error.HTTPError) as e:
        call(server + "/api/sql", {"sql": sql})
    assert e.value.code == 400
    assert call(server + "/api/summary")["postings"] == 3


def test_dashboard_page_is_served(server):
    with urllib.request.urlopen(server + "/") as r:
        assert b"job-market-etl" in r.read()
