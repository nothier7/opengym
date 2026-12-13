-- Read-only OpenGym demo report. Count agreements, not payment events.
-- The first two rows describe each service. The third combines them.
-- Counts cover new contracts this calendar year through today. Monthly
-- value covers all contracts active today, even if signed last year.
WITH contracts AS (
    SELECT 'Municipal subscriptions' AS service, s.start_date, s.end_date, s.status,
           CASE WHEN s.billing_cycle = 'annual' THEN p.annual_price / 12
                ELSE p.monthly_price END AS monthly_value
      FROM municipal_subscriptions s JOIN subscription_plans p USING (plan_id)
    UNION ALL
    SELECT 'Platform advertising', start_date, end_date, status, monthly_fee FROM ads
), services(service) AS (
    VALUES ('Municipal subscriptions'), ('Platform advertising')
), metrics AS (
    SELECT s.service,
           CASE WHEN c.status = 'active' AND c.start_date <= CURRENT_DATE
                 AND (c.end_date IS NULL OR c.end_date >= CURRENT_DATE)
                THEN c.monthly_value ELSE 0 END AS value_today,
           CASE WHEN c.start_date BETWEEN date_trunc('year', CURRENT_DATE)::date AND CURRENT_DATE
                THEN extract(month FROM c.start_date) END AS start_month
      FROM services s LEFT JOIN contracts c USING (service)
)
SELECT coalesce(service, 'Combined') AS service,
       round(sum(value_today), 2) AS active_monthly_value_usd,
       count(start_month) AS new_contracts_ytd,
       count(*) FILTER (WHERE start_month = 1) AS jan,
       count(*) FILTER (WHERE start_month = 2) AS feb,
       count(*) FILTER (WHERE start_month = 3) AS mar,
       count(*) FILTER (WHERE start_month = 4) AS apr,
       count(*) FILTER (WHERE start_month = 5) AS may,
       count(*) FILTER (WHERE start_month = 6) AS jun,
       count(*) FILTER (WHERE start_month = 7) AS jul,
       count(*) FILTER (WHERE start_month = 8) AS aug,
       count(*) FILTER (WHERE start_month = 9) AS sep,
       count(*) FILTER (WHERE start_month = 10) AS oct,
       count(*) FILTER (WHERE start_month = 11) AS nov,
       count(*) FILTER (WHERE start_month = 12) AS dec
  FROM metrics
 GROUP BY ROLLUP(service)
 ORDER BY grouping(service), service;
