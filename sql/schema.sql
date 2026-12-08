-- job-market-etl schema
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS companies (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    key         TEXT NOT NULL UNIQUE      -- 'United Media' and 'Unitedmedia GmbH' -> 'unitedmedia'
);

CREATE TABLE IF NOT EXISTS jobs (
    id            INTEGER PRIMARY KEY,
    source        TEXT NOT NULL,
    source_id     TEXT NOT NULL,
    fingerprint   TEXT NOT NULL,          -- same role re-posted on another board
    title         TEXT NOT NULL,
    company_id    INTEGER NOT NULL REFERENCES companies(id),
    location      TEXT,
    remote        INTEGER NOT NULL DEFAULT 0,
    salary_min    INTEGER,
    salary_max    INTEGER,
    url           TEXT NOT NULL,
    description   TEXT,
    posted_at     TEXT NOT NULL,          -- ISO 8601, UTC
    first_seen    TEXT NOT NULL,
    last_seen     TEXT NOT NULL,
    match_score   REAL,
    UNIQUE (source, source_id)
);

CREATE INDEX IF NOT EXISTS idx_jobs_posted ON jobs(posted_at);
CREATE INDEX IF NOT EXISTS idx_jobs_fingerprint ON jobs(fingerprint);
CREATE INDEX IF NOT EXISTS idx_jobs_score ON jobs(match_score);

CREATE TABLE IF NOT EXISTS tags (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL UNIQUE COLLATE NOCASE
);

CREATE TABLE IF NOT EXISTS job_tags (
    job_id  INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    tag_id  INTEGER NOT NULL REFERENCES tags(id),
    PRIMARY KEY (job_id, tag_id)
);

CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY,
    started_at  TEXT NOT NULL,
    source      TEXT NOT NULL,
    fetched     INTEGER NOT NULL DEFAULT 0,
    inserted    INTEGER NOT NULL DEFAULT 0,
    error       TEXT
);
