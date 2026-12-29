# Data dictionary

## Sources and cleansed data

| Table and grain | Field | Type and meaning |
| --- | --- | --- |
| NPCI benchmark, one published member in Aug 2025 | bank, volume_million | Text bank name and numeric published remitter volume in millions |
| NPCI benchmark | approval_pct, business_pct, technical_pct | Numeric printed percentage points |
| Merchants, one fictional merchant | merchant_id | Integer primary key |
| Merchants | city, category, size_tier | City, merchant category and simulated volume tier, all text |
| Raw attempts, one observed attempt | transaction_id, payment_ref | Integer unique attempt identity and retry group key |
| Raw attempts | merchant_id, bank_name, city | Integer merchant FK, fictional route and redundant city for consistency check |
| Raw attempts | amount_paise, attempt_no | Positive integer hundredths of INR and 1-based sequence |
| Raw attempts | created_at | Local IST timestamp at second precision |
| Raw attempts | payment_status, failure_reason | SUCCESS or FAILED and nullable reason |
| Cleansed transactions, one validated attempt | date_key, week, elapsed, hour | Integer YYYYMMDD, zero-based analysis week, seconds since start, IST hour 0–23 |
| Cleansed transactions | failure_reason, failure_class, route_eligible | Reason with approved sentinel, three-way reason class and 0/1 route response flag |
| Simulation truth, one suppressed merchant | merchant_id, transaction_id | Planting ledger and cutoff attempt ID, local only |

## Power BI import model

| Table | Grain and columns |
| --- | --- |
| FactAttempt | One attempt. Merchant, date, hour, route and reason keys. Amount in paise, terminal payment flag, additive route recovery principal in paise. |
| FactRisk | One three-failure trigger. Merchant/date keys, maturity flag, nullable quiet flag, full-window merchant last seen in IST. |
| DimDate | One observed calendar date. Integer date key, typed date, typed Thursday week start. |
| DimMerchant | One merchant. Surrogate ID, city, category and size tier. |
| DimBank | One fictional bank route. Route name is the key. |
| DimReason | One reason. Reason name is the key and class describes the decline family. |
| MatchedPairs | One no-replacement matched pair. Tier, week, within-stratum rank, IDs and binary outcomes. Disconnected full-period comparison. |
| Scenario | One integer recovery % from 20 to 50. Disconnected what-if selector. |

## Cleaning and integrity

The pipeline preserves the generated raw CSV and exports a separate cleansed transaction CSV. Approved attempts carry a null reason in the raw export. The transformation maps 174,234 such rows to `approved` and derives three-way reason class, hour/date/week and route eligibility. Eleven contract checks cover duplicates, nulls, merchant and city integrity, dates, amounts, statuses and retry chains. All recorded violation counts were zero. Invalid input raises an error rather than dropping or imputing rows. PostgreSQL enforces keys, FK, allowed values and retry uniqueness. [Profile and rule counts](python-results.json)
