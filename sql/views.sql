-- one row per real-world opening (duplicates across boards collapsed)
DROP VIEW IF EXISTS v_unique_jobs;
CREATE VIEW v_unique_jobs AS
SELECT j.*
FROM jobs j
WHERE j.id = (
    SELECT j2.id FROM jobs j2
    WHERE j2.fingerprint = j.fingerprint
    ORDER BY j2.posted_at, j2.id
    LIMIT 1
);

-- how often each tag shows up, this week vs. the 3 weeks before
DROP VIEW IF EXISTS v_tag_trend;
CREATE VIEW v_tag_trend AS
WITH tagged AS (
    SELECT t.name AS tag,
           CASE WHEN u.posted_at >= datetime('now', '-7 days') THEN 1 ELSE 0 END AS this_week
    FROM v_unique_jobs u
    JOIN job_tags jt ON jt.job_id = u.id
    JOIN tags t ON t.id = jt.tag_id
    WHERE u.posted_at >= datetime('now', '-28 days')
)
SELECT tag,
       SUM(this_week)                         AS last_7d,
       ROUND((COUNT(*) - SUM(this_week)) / 3.0, 1) AS weekly_avg_prev,
       ROUND(SUM(this_week) - (COUNT(*) - SUM(this_week)) / 3.0, 1) AS change
FROM tagged
GROUP BY tag
HAVING COUNT(*) >= 3;

DROP VIEW IF EXISTS v_top_companies;
CREATE VIEW v_top_companies AS
SELECT c.name AS company,
       COUNT(*) AS openings,
       ROUND(AVG(u.match_score), 1) AS avg_match,
       MAX(u.posted_at) AS latest
FROM v_unique_jobs u
JOIN companies c ON c.id = u.company_id
WHERE u.posted_at >= datetime('now', '-30 days')
GROUP BY c.id;

DROP VIEW IF EXISTS v_salary_by_tag;
CREATE VIEW v_salary_by_tag AS
SELECT t.name AS tag,
       COUNT(*) AS jobs_with_salary,
       CAST(AVG(u.salary_min) AS INTEGER) AS avg_min,
       CAST(AVG(u.salary_max) AS INTEGER) AS avg_max
FROM v_unique_jobs u
JOIN job_tags jt ON jt.job_id = u.id
JOIN tags t ON t.id = jt.tag_id
WHERE u.salary_min IS NOT NULL
GROUP BY t.id
HAVING COUNT(*) >= 2;
