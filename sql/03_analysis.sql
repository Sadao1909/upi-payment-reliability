CREATE VIEW reliability AS
SELECT
    bank_name, city, hour, week,
    GROUPING(bank_name, city, hour, week) AS grouping_mask,
    COUNT(*) AS attempts,
    COUNT(*) FILTER (WHERE payment_status = 'SUCCESS') AS successes,
    COALESCE(SUM(amount_paise) FILTER (WHERE payment_status = 'FAILED'), 0) AS failed_paise,
    COUNT(*) FILTER (WHERE payment_status = 'SUCCESS')::numeric / COUNT(*) AS success_rate
FROM transactions
GROUP BY GROUPING SETS ((), (bank_name), (bank_name, hour), (city), (hour), (week));

CREATE VIEW failure_breakdown AS
SELECT failure_reason, failure_class, COUNT(*) AS attempts, SUM(amount_paise) AS failed_paise
FROM transactions
WHERE payment_status = 'FAILED'
GROUP BY failure_reason, failure_class;

CREATE VIEW recovery_scenarios AS
WITH eligible AS (
    SELECT COUNT(*) AS payments, COALESCE(SUM(amount_paise), 0) AS paise
    FROM terminal_payments
    WHERE route_eligible = 1
)
SELECT rate, payments, paise, ROUND(paise * rate / 100, 2) AS recoverable_inr
FROM eligible CROSS JOIN (VALUES (0.20), (0.35), (0.50)) AS scenarios(rate);

CREATE VIEW npci_summary AS
SELECT
    COUNT(*) AS members,
    SUM(volume_million) AS volume_million,
    SUM(volume_million * approval_pct) / SUM(volume_million) AS approval_pct,
    SUM(volume_million * business_pct) / SUM(volume_million) AS business_pct,
    SUM(volume_million * technical_pct) / SUM(volume_million) AS technical_pct
FROM npci_benchmark;

CREATE VIEW payment_summary AS
SELECT
    COUNT(*) AS payments,
    COUNT(*) FILTER (WHERE payment_status = 'SUCCESS') AS successful_payments
FROM terminal_payments;
