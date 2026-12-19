-- =========================================================================
-- 1. Staging View (T-SQL for MS SQL Server)
-- =========================================================================
IF OBJECT_ID('dbo.stg_identification_events', 'V') IS NOT NULL
    DROP VIEW dbo.stg_identification_events;
GO

CREATE VIEW dbo.stg_identification_events AS
SELECT
    request_id,
    CAST(event_timestamp AS DATE) AS event_date,
    event_timestamp,
    customer_id,
    industry,
    customer_account_id,
    visitor_id,
    true_baseline_visitor_id,
    browser,
    browser_version,
    browser + ' ' + browser_version AS browser_full,
    os,
    COALESCE(ip_type, 'unknown') AS ip_type,
    incognito,
    confidence_score,
    CASE WHEN visitor_id <> true_baseline_visitor_id THEN 1 ELSE 0 END AS is_error,
    CASE WHEN planted_error_type = 'false_negative_fragmentation' THEN 1 ELSE 0 END AS is_fn_fragmentation,
    CASE WHEN planted_error_type = 'false_positive_collision' THEN 1 ELSE 0 END AS is_fp_collision
FROM dbo.raw_identification_events;
GO


-- =========================================================================
-- 2. Daily Customer Accuracy Rollup
-- =========================================================================
IF OBJECT_ID('dbo.fct_daily_customer_accuracy', 'U') IS NOT NULL
    DROP TABLE dbo.fct_daily_customer_accuracy;
GO

SELECT
    event_date,
    customer_id,
    industry,
    COUNT(*) AS total_requests,
    COUNT(DISTINCT customer_account_id) AS unique_accounts,
    COUNT(DISTINCT visitor_id) AS unique_visitors,
    SUM(is_error) AS total_errors,
    SUM(is_fn_fragmentation) AS fn_fragmentation_count,
    SUM(is_fp_collision) AS fp_collision_count,
    ROUND(1.0 - (CAST(SUM(is_error) AS FLOAT) / COUNT(*)), 4) AS accuracy_rate,
    ROUND(CAST(SUM(is_fn_fragmentation) AS FLOAT) / COUNT(*), 4) AS fn_rate,
    ROUND(CAST(SUM(is_fp_collision) AS FLOAT) / COUNT(*), 4) AS fp_rate,
    ROUND(AVG(CAST(confidence_score AS FLOAT)), 4) AS avg_confidence_score
INTO dbo.fct_daily_customer_accuracy
FROM dbo.stg_identification_events
GROUP BY event_date, customer_id, industry;
GO


-- =========================================================================
-- 3. Root-Cause Attribution Mart
-- =========================================================================
IF OBJECT_ID('dbo.fct_error_root_causes', 'U') IS NOT NULL
    DROP TABLE dbo.fct_error_root_causes;
GO

SELECT
    event_date,
    customer_id,
    industry,
    browser_full,
    ip_type,
    incognito,
    COUNT(*) AS total_requests,
    SUM(is_fn_fragmentation) AS fn_count,
    SUM(is_fp_collision) AS fp_count,
    ROUND(CAST(SUM(is_error) AS FLOAT) / COUNT(*), 4) AS error_rate
INTO dbo.fct_error_root_causes
FROM dbo.stg_identification_events
GROUP BY event_date, customer_id, industry, browser_full, ip_type, incognito;
GO