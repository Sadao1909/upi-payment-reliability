"""Validate raw attempts and derive analysis keys without repairing source rows."""

import pandas as pd

from .simulate import END, REASONS, ROUTABLE, START

END_SECONDS = int((END - START).total_seconds())
HORIZON = 7 * 86_400


def clean(
    raw: pd.DataFrame, merchants: pd.DataFrame
) -> tuple[pd.DataFrame, dict]:
    """Reject invalid keys, dates, amounts, retry chains and reason/status pairs."""
    rows = raw.sort_values(["created_at", "transaction_id"]).copy()
    good_reason = (
        rows["payment_status"].eq("SUCCESS") & rows["failure_reason"].isna()
    ) | (
        rows["payment_status"].eq("FAILED")
        & rows["failure_reason"].isin(set(REASONS) - {"approved"})
    )
    payments = rows.groupby("payment_ref", sort=False)
    expected_sequence = payments.cumcount() + 1
    prior_status = payments["payment_status"].shift()
    prior_time = payments["created_at"].shift()
    failed_checks = {
        "duplicate_attempt_ids": int(rows["transaction_id"].duplicated().sum()),
        "duplicate_merchants": int(merchants["merchant_id"].duplicated().sum()),
        "missing_required_fields": int(
            rows.drop(columns="failure_reason").isna().any(axis=1).sum()
        ),
        "orphan_merchants": int((~rows["merchant_id"].isin(merchants["merchant_id"])).sum()),
        "inconsistent_city": int(
            rows["city"].ne(rows["merchant_id"].map(merchants.set_index("merchant_id")["city"])).sum()
        ),
        "invalid_status_reason_pairs": int((~good_reason).sum()),
        "out_of_window": int((~rows["created_at"].between(START, END, inclusive="left")).sum()),
        "nonpositive_amounts": int(rows["amount_paise"].le(0).sum()),
        "invalid_attempt_sequence": int(
            (rows["attempt_no"].ne(expected_sequence) | rows["attempt_no"].gt(2)).sum()
        ),
        "invalid_retry_predecessors": int(
            (
                rows["attempt_no"].eq(2)
                & (
                    prior_status.ne("FAILED")
                    | (rows["created_at"] - prior_time).ne(pd.Timedelta(seconds=45))
                    | payments["amount_paise"].shift().ne(rows["amount_paise"])
                    | payments["merchant_id"].shift().ne(rows["merchant_id"])
                    | payments["bank_name"].shift().ne(rows["bank_name"])
                )
            ).sum()
        ),
    }
    if any(failed_checks.values()):
        raise ValueError(f"Source contract failed: {failed_checks}")
    rows["failure_reason"] = rows["failure_reason"].fillna("approved")
    rows["failure_class"] = rows["failure_reason"].map(REASONS)
    rows["elapsed"] = (rows["created_at"] - START).dt.total_seconds().astype("int64")
    rows["date_key"] = rows["created_at"].dt.strftime("%Y%m%d").astype("int64")
    rows["hour"] = rows["created_at"].dt.hour
    rows["week"] = (rows["elapsed"] // HORIZON).astype("int64")
    rows["route_eligible"] = rows["failure_reason"].isin(ROUTABLE).astype("int64")
    profile = {
        "checks": failed_checks,
        "rows_read": len(raw),
        "rows_rejected": 0,
        "null_failure_reasons_before": int(raw["failure_reason"].isna().sum()),
        "reason_nulls_normalized": int(rows["failure_reason"].eq("approved").sum()),
        "min_created_at_ist": str(rows["created_at"].min()),
        "max_created_at_ist": str(rows["created_at"].max()),
        "amount_paise_quantiles": {
            str(q): float(rows["amount_paise"].quantile(q)) for q in (0, 0.5, 0.95, 0.99, 1)
        },
        "raw_dataframe_bytes": int(raw.memory_usage(deep=True).sum()),
    }
    return rows, profile
