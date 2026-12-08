# job-market-etl

A small ETL pipeline that collects job postings from public job-board APIs, loads them into a
normalised SQLite database, scores each posting against a configurable skills profile and
delivers a daily digest by email or Telegram. It runs on a GitHub Actions
schedule, so there is nothing to keep running locally.

Because everything lands in a real database, it also answers questions like *which skills are
showing up more this week* or *which companies are hiring the most*, using plain SQL.

## What it does

- **Collects** postings from [Remotive](https://remotive.com), [Arbeitnow](https://www.arbeitnow.com)
  and [Remote OK](https://remoteok.com) (public APIs, no keys needed). Retries with backoff, and one
  board failing doesn't stop the others. Every run is logged to a `runs` table.
- **Stores** them in a normalised SQLite schema (`jobs`, `companies`, `tags`, `job_tags`, `runs`)
  with indexes on the columns the reports filter on. Re-running is idempotent: known postings only
  get their `last_seen` refreshed, and postings not seen for 60 days are pruned.
- **De-duplicates** the same opening posted on several boards using a fingerprint of the company
  and normalised title (`v_unique_jobs` view). Company names are normalised too, so
  "United Media" and "Unitedmedia GmbH" count as one company.
- **Scores** each job 0–100 against `profile.toml`: weighted skill matches, a bonus for target
  titles, a penalty when the posting asks for more years than you have, and a block-list for
  titles like "Senior" or "Principal".
- **Reports** with SQL views: trending tags (last 7 days vs. the previous 3-week average using a
  CTE), most active companies, and salary ranges per tag.
- **Delivers** a Markdown digest by email (SMTP) or Telegram, configured through env vars /
  repository secrets.

## Quick start

```bash
python -m job_market_etl fetch          # pull from all sources into job_market.db
python -m job_market_etl digest         # print today's digest
python -m job_market_etl health         # per-source runs / failures for the last week
```

Needs Python 3.11+ and nothing outside the standard library (pytest for the tests).

### Web dashboard

```bash
python -m job_market_etl serve          # then open http://127.0.0.1:8000
```

A small dashboard on top of the same database: run the pipeline from the browser and watch each
stage (extract, load, score, deliver) update, browse the top matches, see which skills and
employers show up most, preview the daily digest, and run read-only SQL against the tables and
views. It is served by `http.server` from the standard library; the SQL console opens the
database in read-only mode, so queries cannot change data.

```
$ python -m job_market_etl fetch
remotive   fetched   14  new  14
arbeitnow  fetched  600  new 600
remoteok   fetched  100  new 100
done: 714 new, 0 expired
```

Ad-hoc queries go straight to the database:

```bash
python -m job_market_etl sql "SELECT tag, last_7d, change FROM v_tag_trend ORDER BY change DESC LIMIT 5"
python -m job_market_etl sql "SELECT company, openings FROM v_top_companies ORDER BY openings DESC LIMIT 5"
```

## Example digest

```
## New matches (3)
- 59 AI Engineer - Analytics & End-User Insights — Intersnack IT KG (Düsseldorf) · via arbeitnow
- 51 Data Engineer - AI Pipelines & DataOps — Intersnack IT KG (Düsseldorf) · via arbeitnow
- 42 Growth Engineer – Outbound & Data Automation — eFLY Marketplace Services GmbH · via arbeitnow

## Most active companies (30 days)
| company                 | openings | avg match |
|-------------------------|----------|-----------|
| Unitedmedia             | 36       | 9.7       |
| SwissPeak Partners GmbH | 23       | 3.2       |
```

## Running it on a schedule

`.github/workflows/daily.yml` runs `fetch` and `digest --send` every morning. The database is
carried between runs with `actions/cache`, so "new since yesterday" and the weekly trends keep
working. The digest is also uploaded as a build artifact.

To get it delivered, add these repository secrets (any of the two groups):

| secret | used for |
|---|---|
| `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `DIGEST_TO` | email (e.g. a Gmail app password) |
| `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID` | Telegram bot message |

## Tuning the matches

Edit `profile.toml`:

```toml
titles = ["python", "automation", "backend", "data engineer"]
avoid = ["senior", "principal", "intern"]
max_years_required = 3

[skills]
python = 5
sql = 4
automation = 4
selenium = 3
```

## Project layout

```
job_market_etl/
  sources/      one module per job board: fetch_listings() + parse_listings()
  db.py         connection, upserts, pruning
  match.py      scoring against profile.toml
  report.py     queries behind the digest
  notify.py     email / telegram
  web.py        dashboard server + JSON API (static/dashboard.html)
  cli.py        fetch | digest | sql | serve | health
sql/
  schema.sql    tables + indexes
  views.sql     de-dup, trends, companies, salaries
tests/          parsers, upserts/de-dup, scoring, dashboard API (run with: pytest)
```

## Adding a source

Write a module in `job_market_etl/sources/` with a `parse_listings(payload)` that yields `Job` objects and a
`fetch()` that calls the API, then register it in `sources/__init__.py`. Add a small JSON fixture
and a parser test.

## Notes

Listings belong to the boards they come from; the digest always links back to the original
posting and credits the source, as their API terms ask.

## License

MIT
