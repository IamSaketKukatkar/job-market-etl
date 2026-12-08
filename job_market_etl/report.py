from datetime import date


def get_new_matches(con, since, min_score=40, limit=25):
    return con.execute(
        """
        SELECT u.title, c.name AS company, u.location, u.url, u.source, u.match_score,
               u.salary_min, u.salary_max, u.posted_at
        FROM v_unique_jobs u JOIN companies c ON c.id = u.company_id
        WHERE u.first_seen >= ? AND u.match_score >= ?
        ORDER BY u.match_score DESC, u.posted_at DESC
        LIMIT ?
        """,
        (since, min_score, limit),
    ).fetchall()


def get_trending_tags(con, limit=10):
    return con.execute(
        "SELECT * FROM v_tag_trend ORDER BY change DESC, last_7d DESC LIMIT ?", (limit,)
    ).fetchall()


def get_top_companies(con, limit=10):
    return con.execute(
        "SELECT * FROM v_top_companies ORDER BY openings DESC, avg_match DESC LIMIT ?", (limit,)
    ).fetchall()


def get_source_health(con):
    return con.execute(
        """
        SELECT source, COUNT(*) AS runs, SUM(error IS NOT NULL) AS failures,
               SUM(inserted) AS inserted, MAX(started_at) AS last_run
        FROM runs WHERE started_at >= datetime('now', '-7 days')
        GROUP BY source ORDER BY source
        """
    ).fetchall()


def _format_salary_range(r):
    if r["salary_min"] and r["salary_max"]:
        return f"${r['salary_min']:,}–${r['salary_max']:,}"
    return ""


def render_digest_markdown(con, since):
    out = [f"# Job digest — {date.today():%d %b %Y}", ""]
    rows = get_new_matches(con, since)
    out.append(f"## New matches ({len(rows)})")
    if not rows:
        out.append("_Nothing new above the score threshold._")
    for r in rows:
        extra = " · ".join(x for x in [r["location"], _format_salary_range(r)] if x)
        out.append(f"- **{r['match_score']:.0f}** [{r['title']}]({r['url']}) — {r['company']}"
                   + (f" ({extra})" if extra else "") + f" · via {r['source']}")

    out += ["", "## Trending skills (last 7 days vs prior 3-week avg)", "| tag | last 7d | prev avg | change |", "|---|---|---|---|"]
    for t in get_trending_tags(con):
        out.append(f"| {t['tag']} | {t['last_7d']} | {t['weekly_avg_prev']} | {t['change']:+} |")

    out += ["", "## Most active companies (30 days)", "| company | openings | avg match |", "|---|---|---|"]
    for c in get_top_companies(con):
        out.append(f"| {c['company']} | {c['openings']} | {c['avg_match'] or '-'} |")

    out += ["", "---", "Listings from [Remotive](https://remotive.com), [Arbeitnow](https://www.arbeitnow.com) "
            "and [Remote OK](https://remoteok.com). Apply on the original posting."]
    return "\n".join(out)
