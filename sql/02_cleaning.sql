CREATE VIEW invalid_retries AS
SELECT retry.transaction_id
FROM transactions AS retry
LEFT JOIN transactions AS first_attempt
    ON retry.payment_ref = first_attempt.payment_ref AND first_attempt.attempt_no = 1
WHERE retry.attempt_no = 2
    AND (
        first_attempt.transaction_id IS NULL
        OR first_attempt.payment_status <> 'FAILED'
        OR retry.elapsed - first_attempt.elapsed <> 45
        OR retry.amount_paise <> first_attempt.amount_paise
        OR retry.merchant_id <> first_attempt.merchant_id
        OR retry.bank_name <> first_attempt.bank_name
    );

CREATE VIEW terminal_payments AS
SELECT DISTINCT ON (payment_ref) *
FROM transactions
ORDER BY payment_ref, attempt_no DESC;

CREATE VIEW merchant_activity AS
SELECT
    transaction_id, merchant_id, payment_status, elapsed, date_key, week,
    COUNT(*) FILTER (WHERE payment_status = 'SUCCESS') OVER merchant_order AS run_group,
    LEAD(elapsed) OVER merchant_order AS next_elapsed
FROM transactions
WINDOW merchant_order AS (
    PARTITION BY merchant_id ORDER BY elapsed, transaction_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
);

CREATE VIEW risk_events AS
WITH numbered_failures AS (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY merchant_id, run_group ORDER BY elapsed, transaction_id
        ) AS run_position
    FROM merchant_activity
    WHERE payment_status = 'FAILED'
)
SELECT
    merchant_id, transaction_id, elapsed, date_key,
    (elapsed + 604800 < 7776000)::integer AS mature,
    CASE WHEN elapsed + 604800 < 7776000 THEN
        (next_elapsed IS NULL OR next_elapsed > elapsed + 604800)::integer
    END AS quiet
FROM numbered_failures
WHERE run_position = 3;

CREATE VIEW matched_pairs AS
WITH exposed AS (
    SELECT DISTINCT ON (merchant_id) merchant_id, elapsed, quiet
    FROM risk_events
    WHERE mature = 1 AND elapsed >= 1209600
    ORDER BY merchant_id, elapsed, transaction_id
),
controls AS (
    SELECT DISTINCT ON (a.merchant_id) a.merchant_id, a.elapsed,
        (a.next_elapsed IS NULL OR a.next_elapsed > a.elapsed + 604800)::integer AS quiet
    FROM merchant_activity AS a
    WHERE a.elapsed >= (14 + a.merchant_id % 69) * 86400
        AND a.elapsed + 604800 < 7776000
        AND NOT EXISTS (
            SELECT 1 FROM risk_events AS r WHERE r.merchant_id = a.merchant_id
        )
    ORDER BY a.merchant_id, a.elapsed, a.transaction_id
),
ranked_exposed AS (
    SELECT e.*, m.size_tier, e.elapsed / 604800 AS week,
        ROW_NUMBER() OVER (
            PARTITION BY m.size_tier, e.elapsed / 604800 ORDER BY e.elapsed, e.merchant_id
        ) AS pair_rank
    FROM exposed AS e JOIN merchants AS m USING (merchant_id)
),
ranked_control AS (
    SELECT c.*, m.size_tier, c.elapsed / 604800 AS week,
        ROW_NUMBER() OVER (
            PARTITION BY m.size_tier, c.elapsed / 604800 ORDER BY c.elapsed, c.merchant_id
        ) AS pair_rank
    FROM controls AS c JOIN merchants AS m USING (merchant_id)
)
SELECT
    size_tier, week, pair_rank, e.merchant_id AS merchant_id_exposed,
    c.merchant_id AS merchant_id_control, e.quiet AS quiet_exposed,
    c.quiet AS quiet_control
FROM ranked_exposed AS e
JOIN ranked_control AS c USING (size_tier, week, pair_rank);
