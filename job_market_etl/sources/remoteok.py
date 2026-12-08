"""https://remoteok.com/api  (first element is a legal notice, not a job)"""
from ..http import fetch_json
from ..models import Job
from ..text import html_to_text, to_utc_timestamp

URL = "https://remoteok.com/api"


def parse_listings(payload):
    for j in payload:
        if "id" not in j or "position" not in j:
            continue
        yield Job(
            source="remoteok",
            source_id=str(j["id"]),
            title=j["position"].strip(),
            company=(j.get("company") or "unknown").strip(),
            url=j["url"],
            posted_at=to_utc_timestamp(j.get("epoch") or j["date"]),
            location=j.get("location") or "",
            remote=True,
            salary_min=j.get("salary_min") or None,
            salary_max=j.get("salary_max") or None,
            description=html_to_text(j.get("description", "")),
            tags=[t.lower() for t in j.get("tags", [])],
        )


def fetch_listings():
    return list(parse_listings(fetch_json(URL)))
