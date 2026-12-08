import hashlib
import re
from dataclasses import dataclass, field


@dataclass
class Job:
    source: str
    source_id: str
    title: str
    company: str
    url: str
    posted_at: str
    location: str = ""
    remote: bool = False
    salary_min: int | None = None
    salary_max: int | None = None
    description: str = ""
    tags: list[str] = field(default_factory=list)

    @property
    def fingerprint(self) -> str:
        """Same company + normalised title = same opening, whatever board it came from."""
        title = re.sub(r"\(.*?\)|[^a-z0-9 ]", " ", self.title.lower())
        title = re.sub(r"\b(sr|senior|jr|junior|remote|hybrid)\b", " ", title)
        key = re.sub(r"\s+", " ", f"{self.company.lower().strip()}|{title}").strip()
        return hashlib.sha1(key.encode()).hexdigest()[:16]
