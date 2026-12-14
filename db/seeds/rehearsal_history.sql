-- Disposable rehearsal databases only. Keep today's active contracts unchanged.
WITH history AS (
    SELECT date_trunc('month', current_date) - n * interval '1 month' AS m, n
    FROM generate_series(1, 11) AS n
)
INSERT INTO ads (partner_id, image_url, monthly_fee, start_date, end_date, status)
SELECT 1, '/demo/past-campaign.png', 45 + 15 * ((n + slot) % 6),
       m::date, (m + interval '1 month - 1 day')::date, 'ended'
FROM history
CROSS JOIN LATERAL generate_series(1, (ARRAY[1,3,2,4,3,1,2,3,1,2,1])[n]) AS slot;

-- Monthly agreements before the annual upgrade.
INSERT INTO municipal_subscriptions
    (municipality_id, plan_id, billing_cycle, start_date, end_date, status)
SELECT 1, 1, 'monthly', m::date, (m + interval '1 month - 1 day')::date, 'expired'
FROM generate_series(date_trunc('month', current_date) - interval '11 months',
                     date_trunc('year', current_date) - interval '1 month',
                     interval '1 month') AS m;
