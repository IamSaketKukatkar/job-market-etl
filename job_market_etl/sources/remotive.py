"""https://remotive.com/api-documentation"""
from ..http import fetch_json
from ..models import Job
from ..text import parse_salary_range, html_to_text, to_utc_timestamp

URL = "https://remotive.com/api/remote-jobs?category=software-dev"


def parse_listings(payload):
    for j in payload.get("jobs", []):
        lo, hi = parse_salary_range(j.get("salary"))
        yield Job(
            source="remotive",
            source_id=str(j["id"]),
            title=j["title"].strip(),
            company=j["company_name"].strip(),
            url=j["url"],
            posted_at=to_utc_timestamp(j["publication_date"]),
            location=j.get("candidate_required_location") or "",
            remote=True,
            salary_min=lo,
            salary_max=hi,
            description=html_to_text(j.get("description", "")),
            tags=[t.lower() for t in j.get("tags", [])],
        )


def fetch_listings():
    return list(parse_listings(fetch_json(URL)))
