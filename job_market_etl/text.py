import html
import re
from datetime import datetime, timezone


def html_to_text(s: str) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", s)).strip()


def to_utc_timestamp(value) -> str:
    """Accepts epoch seconds or an ISO-ish string, returns UTC 'YYYY-MM-DD HH:MM:SS'."""
    if isinstance(value, (int, float)):
        dt = datetime.fromtimestamp(value, tz=timezone.utc)
    else:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def parse_salary_range(text):
    """'$80k - $100k', '80,000-100,000 USD' -> (80000, 100000). Returns (None, None) if unclear."""
    if not text:
        return None, None
    nums = []
    for n, k in re.findall(r"(\d[\d,.]*)\s*(k)?", str(text).lower()):
        try:
            v = float(n.replace(",", ""))
        except ValueError:
            continue
        if k:
            v *= 1000
        if v >= 1000:
            nums.append(int(v))
    if not nums:
        return None, None
    return min(nums), max(nums)
