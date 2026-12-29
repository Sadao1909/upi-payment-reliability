# UPI payment reliability and merchant retention

Payment operations teams need to identify when failed UPI attempts warrant investigation. Merchant operations must decide whom to contact, while routing teams need to size a fallback pilot. Track attempt success, seven-day inactivity after repeated failure, and eligible payment value under explicit recovery assumptions.

## Data

- **Observed aggregate benchmark.** Four selected NPCI remitter banks in August 2025 total 8,935.81 million published transactions. Their volume-weighted rates were **93.93% approved, 5.67% business declines and 0.40% technical declines**. These four rows do not represent the full UPI network. NPCI publishes rounded figures. The official page does not show an explicit redistribution license for the table. The repository includes four attributed numeric rows for calibration and analysis. [NPCI UPI Ecosystem Statistics](https://www.npci.org.in/what-we-do/upi/upi-ecosystem-statistics)
- **Synthetic merchant and payment records.** The January–March 2026 simulation generated 188,505 observed attempts, 185,081 payments and 500 fictional merchants. NPCI rates anchor baseline probabilities. Route IDs, retries, incidents, payments, merchant outcomes and scenario values are simulated. [Generation rules](docs/methodology.md)

## Findings and decisions

| Finding | Operational decision |
| --- | --- |
| Attempt success was **92.43%** and eventual payment success was **94.14%**. There were 14,271 failed attempts. Retry outcomes and the payment denominator explain the difference. | Monitor both levels. Use the route-hour matrix to identify incident windows and confirm denominators before escalation. |
| Insufficient funds drove **7,053** failed attempts and **₹2.91m** in failed attempt value. Route C had **90.45%** attempt success versus **94.08%** for Route B. | Separate business-decline messaging from route incidents. Review Route C’s hourly technical rate before prioritizing a fallback pilot. |
| **29 of 138** matched exposed merchants went quiet for seven days versus **0 of 138** controls. The paired gap was **21.0 percentage points** with a 95% bootstrap interval of **14.5–27.5 points**. | Use the third-failure flag to prototype outreach. Measure whether flagged merchants return in a real holdout before interpreting the result as retention impact. |
| **1,210** unresolved route-eligible payments carried **₹494,277.01** in principal. At 20%, 35% and 50% recovery, the scenarios yield **₹98,855.40**, **₹172,996.95** and **₹247,138.51**. | Pilot fallback only on eligible technical response codes, with payment-reference idempotency, reconciliation and a measured retry cost. |

The merchant method recovers a planted effect. The modeled scenario estimates gross recoverable principal. The simulation cannot estimate real UPI churn, revenue, routing performance or causality.

[One-page project summary](docs/brief.md) · [Metric definitions and limitations](docs/methodology.md) · [Data dictionary](docs/data-dictionary.md) · [Reconciliation](docs/sql-reconciliation.json)

![Four verified findings from the simulation](images/findings.png)

## Model and dashboard

```mermaid
flowchart LR
    Date --> Attempt
    Date --> RiskEvent
    Merchant --> Attempt
    Merchant --> RiskEvent
    Bank --> Attempt
    Reason --> Attempt
    Scenario["Recovery rate (disconnected)"]
    Pairs["Matched pairs (fixed snapshot)"]
```

[Editable Power BI project](dashboard/UPI.pbip) · [PDF export](dashboard/UPI_Dashboard.pdf) · [Desktop validation](docs/validation.md)

![Reliability dashboard exported from Power BI Desktop](images/01_reliability.png)

[Merchant risk dashboard screenshot](images/02_merchant_risk.png)

## Reproduce

From the repository root with Python 3.12+ and Node.js 20+:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest discover -s tests -v
.venv\Scripts\python -m upi --configure-dashboard
npm ci
npm run sql
.venv\Scripts\python scripts/reconcile.py
```

SQL runs in PostgreSQL 17.5 through PGlite. The runner loads actual generated rows via PostgreSQL `COPY`, evaluates all analysis views, and benchmarks a merchant lookup with `EXPLAIN (ANALYZE, BUFFERS)`. Python and SQL compare headline counts, integer paise, granular reliability cuts, risk events, matched pairs and all three recovery scenarios. Use the [analysis notebook](notebooks/01_analysis.ipynb) to explore the verified outputs. Generated detailed files and Power BI’s local cache are ignored.
