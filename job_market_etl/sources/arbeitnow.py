"""https://www.arbeitnow.com/api/job-board-api"""
from ..http import fetch_json
from ..models import Job
from ..text import html_to_text, to_utc_timestamp

URL = "https://www.arbeitnow.com/api/job-board-api"


def parse_listings(payload):
    for j in payload.get("data", []):
        yield Job(
            source="arbeitnow",
            source_id=j["slug"],
            title=j["title"].strip(),
            company=j["company_name"].strip(),
            url=j["url"],
            posted_at=to_utc_timestamp(j["created_at"]),
            location=j.get("location") or "",
            remote=bool(j.get("remote")),
            description=html_to_text(j.get("description", "")),
            tags=[t.lower() for t in j.get("tags", [])],
        )


def fetch_listings(pages=2):
    jobs = []
    for page in range(1, pages + 1):
        jobs.extend(parse_listings(fetch_json(f"{URL}?page={page}")))
    return jobs
