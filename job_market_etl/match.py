"""Score a job 0-100 against a profile.toml."""
import re
import tomllib


def load_profile(path="profile.toml"):
    with open(path, "rb") as f:
        return tomllib.load(f)


def _contains_term(text, term):
    return re.search(rf"(?<![a-z0-9]){re.escape(term.lower())}(?![a-z0-9])", text) is not None


def build_match_scorer(profile):
    skills = {k.lower(): float(v) for k, v in profile.get("skills", {}).items()}
    title_words = [w.lower() for w in profile.get("titles", [])]
    avoid = [w.lower() for w in profile.get("avoid", [])]
    max_years = profile.get("max_years_required", 99)
    total = sum(skills.values()) or 1

    def score_job(job):
        title = job.title.lower()
        if any(_contains_term(title, w) for w in avoid):
            return 0.0
        text = f"{title} {' '.join(job.tags)} {job.description.lower()}"

        got = sum(w for s, w in skills.items() if _contains_term(text, s))
        pts = 70 * got / total
        if any(_contains_term(title, w) for w in title_words):
            pts += 30

        years = [int(y) for y in re.findall(r"(\d{1,2})\+?\s*(?:years|yrs)", text)]
        if years and min(years) > max_years:
            pts *= 0.4
        return round(min(pts, 100), 1)

    return score_job
