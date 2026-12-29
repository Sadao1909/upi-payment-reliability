"""Compute descriptive metrics, merchant outcomes and route scenarios in pandas."""

import numpy as np
import pandas as pd

from .transform import END_SECONDS, HORIZON

DIMENSIONS = ["bank_name", "city", "hour", "week"]
SCENARIOS = (0.20, 0.35, 0.50)


def risk_events(attempts: pd.DataFrame) -> pd.DataFrame:
    """Mark the third failure in each run and its seven-day outcome."""
    ordered = attempts.sort_values(["merchant_id", "elapsed", "transaction_id"])
    merchant = ordered["merchant_id"]
    failed = ordered["payment_status"].eq("FAILED")
    run = (~failed).groupby(merchant).cumsum()
    position = failed.groupby([merchant, run]).cumsum()
    next_attempt = ordered.groupby("merchant_id")["elapsed"].shift(-1)
    event = ordered.loc[position.eq(3), ["merchant_id", "transaction_id", "elapsed", "date_key"]].copy()
    event["mature"] = event["elapsed"].add(HORIZON).lt(END_SECONDS).astype(int)
    quiet = next_attempt.loc[event.index].gt(event["elapsed"] + HORIZON)
    quiet |= next_attempt.loc[event.index].isna()
    event["quiet"] = quiet.astype("Int64").where(event["mature"].eq(1))
    return event.reset_index(drop=True)


def matched_pairs(
    attempts: pd.DataFrame, events: pd.DataFrame, merchants: pd.DataFrame
) -> pd.DataFrame:
    """Rank-pair distinct merchants by size tier and index week."""
    eligible = events.loc[
        events["mature"].eq(1) & events["elapsed"].ge(2 * HORIZON)
    ].drop_duplicates("merchant_id")
    exposed = eligible[["merchant_id", "elapsed", "quiet"]].assign(
        week=eligible["elapsed"] // HORIZON
    )
    candidate = attempts.loc[~attempts["merchant_id"].isin(events["merchant_id"])].copy()
    candidate["next"] = candidate.groupby("merchant_id")["elapsed"].shift(-1)
    pseudo_day = 14 + candidate["merchant_id"].mod(69)
    control = candidate.loc[
        candidate["elapsed"].ge(pseudo_day * 86_400)
        & candidate["elapsed"].add(HORIZON).lt(END_SECONDS)
    ].drop_duplicates("merchant_id").copy()
    control["quiet"] = (
        control["next"].isna() | control["next"].gt(control["elapsed"] + HORIZON)
    ).astype(int)
    tiers = merchants.set_index("merchant_id")["size_tier"]
    for group in (exposed, control):
        group["size_tier"] = group["merchant_id"].map(tiers).astype(str)
        group.sort_values(["elapsed", "merchant_id"], inplace=True)
        group["pair_rank"] = group.groupby(["size_tier", "week"]).cumcount() + 1
    keys = ["size_tier", "week", "pair_rank"]
    columns = keys + ["merchant_id", "quiet"]
    return exposed[columns].merge(
        control[columns], on=keys, suffixes=("_exposed", "_control"), validate="1:1"
    ).sort_values(keys).reset_index(drop=True)


def summarize(
    attempts: pd.DataFrame, merchants: pd.DataFrame
) -> tuple[dict, dict[str, pd.DataFrame]]:
    """Summarize attempts and payments independently from the SQL implementation."""
    rows = attempts.assign(
        success=attempts["payment_status"].eq("SUCCESS").astype(int),
        failed_paise=attempts["amount_paise"].where(
            attempts["payment_status"].eq("FAILED"), 0
        ),
    )
    terminal = rows.drop_duplicates("payment_ref", keep="last")
    eligible = terminal.loc[terminal["route_eligible"].eq(1)].copy()
    events = risk_events(rows)
    pairs = matched_pairs(rows, events, merchants)
    differences = (
        pairs["quiet_exposed"].astype(int) - pairs["quiet_control"]
    ).to_numpy()
    rng = np.random.default_rng(630)
    bootstrap = rng.choice(differences, (10_000, len(differences))).mean(axis=1)
    paired_ci = np.quantile(bootstrap, [0.025, 0.975]).tolist()
    risk = events.merge(
        attempts.drop_duplicates("merchant_id", keep="last")[
            ["merchant_id", "created_at"]
        ].rename(columns={"created_at": "last_seen"}),
        on="merchant_id",
        validate="m:1",
    )
    reason = rows.loc[rows["success"].eq(0)].groupby(
        ["failure_reason", "failure_class"], as_index=False
    ).agg(attempts=("transaction_id", "size"), failed_paise=("amount_paise", "sum"))
    finance = int(eligible["amount_paise"].sum())
    totals = {
        "attempts": len(rows),
        "successful_attempts": int(rows["success"].sum()),
        "failed_attempt_paise": int(rows["failed_paise"].sum()),
        "payments": len(terminal),
        "successful_payments": int(terminal["success"].sum()),
        "route_eligible_payments": len(eligible),
        "route_eligible_paise": finance,
        "risk_events": len(events),
        "mature_risk_events": int(events["mature"].sum()),
        "quiet_events": int(events["quiet"].sum()),
        "exposed_merchants": int(
            events.loc[events["mature"].eq(1) & events["elapsed"].ge(2 * HORIZON), "merchant_id"].nunique()
        ),
        "matched_pairs": len(pairs),
        "quiet_exposed_matched": int(pairs["quiet_exposed"].sum()),
        "quiet_control_matched": int(pairs["quiet_control"].sum()),
    }
    metrics = {
        **totals,
        "success_rate": totals["successful_attempts"] / totals["attempts"],
        "eventual_success_rate": totals["successful_payments"] / totals["payments"],
        "scenario_inr": {str(rate): round(finance * rate / 100, 2) for rate in SCENARIOS},
        "matched_risk_difference": float(differences.mean()),
        "bootstrap_95_interval": paired_ci,
    }
    detail = {"reason": reason, "eligible": eligible, "risk": risk, "pairs": pairs}
    for keys in ([name] for name in DIMENSIONS):
        name = keys[0]
        if name == "bank_name":
            keys = ["bank_name", "hour"]
            name = "bank_hour"
        detail[name] = rows.groupby(keys, as_index=False).agg(
            attempts=("transaction_id", "size"),
            successes=("success", "sum"),
            failed_paise=("failed_paise", "sum"),
        )
    detail["bank"] = detail["bank_hour"].groupby("bank_name", as_index=False).sum().drop(columns="hour")
    return metrics, detail


def benchmark_npci(source: pd.DataFrame) -> dict:
    """Produce volume-weighted descriptive rates for the four published rows."""
    rates = ["approval_pct", "business_pct", "technical_pct"]
    volume = source["volume_million"].to_numpy()
    means = np.average(source[rates].to_numpy(), weights=volume, axis=0)
    return {
        "period": "2025-08",
        "members": len(source),
        "volume_million": round(float(volume.sum()), 2),
        **{name: float(value) for name, value in zip(rates, means, strict=True)},
    }
