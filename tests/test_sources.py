from job_market_etl.sources import remoteok, remotive


def test_remoteok_skips_legal_notice(fixture):
    jobs = list(remoteok.parse_listings(fixture("remoteok.json")))
    assert [j.source_id for j in jobs] == ["101", "102"]
    assert jobs[0].description.startswith("Build ETL")
    assert "<" not in jobs[0].description


def test_remotive_salary_and_dates(fixture):
    (job,) = remotive.parse_listings(fixture("remotive.json"))
    assert (job.salary_min, job.salary_max) == (60000, 80000)
    assert job.posted_at == "2026-12-06 10:00:00"
    assert job.tags == ["python", "sql"]


def test_same_opening_same_fingerprint(fixture):
    a = next(remoteok.parse_listings(fixture("remoteok.json")))
    b = next(remotive.parse_listings(fixture("remotive.json")))
    assert a.fingerprint == b.fingerprint
