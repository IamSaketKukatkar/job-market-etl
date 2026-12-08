from job_market_etl.match import build_match_scorer
from job_market_etl.models import Job

PROFILE = {
    "titles": ["python", "automation"],
    "avoid": ["principal"],
    "max_years_required": 3,
    "skills": {"python": 5, "sql": 3, "selenium": 2},
}


def job(title, desc="", tags=()):
    return Job("t", "1", title, "X", "u", "2026-01-01 00:00:00", description=desc, tags=list(tags))


def test_good_match_scores_high():
    s = build_match_scorer(PROFILE)(job("Python Automation Engineer", "python sql selenium"))
    assert s == 100


def test_avoided_title_is_zero():
    assert build_match_scorer(PROFILE)(job("Principal Python Engineer", "python")) == 0


def test_seniority_penalty():
    score = build_match_scorer(PROFILE)
    junior = score(job("Python Developer", "python, 1-2 years"))
    senior = score(job("Python Developer", "python, 7+ years"))
    assert senior < junior


def test_skill_must_be_whole_word():
    # 'sql' inside 'mysqlx' shouldn't count
    assert build_match_scorer(PROFILE)(job("Developer", "mysqlx")) == 0
