"""Generate calibrated synthetic attempts and retain injected-effect truth locally."""

from pathlib import Path

import numpy as np
import pandas as pd

START = pd.Timestamp("2026-01-01")
END = pd.Timestamp("2026-04-01")
DAY = 86_400
CITIES = ["Bengaluru", "Delhi", "Lucknow", "Mumbai", "Pune"]
BANKS = ["Route A", "Route B", "Route C", "Route D"]
REASONS = {
    "approved": "Approved",
    "bank_server_down": "Technical",
    "route_timeout": "Technical",
    "merchant_connection": "Technical",
    "insufficient_funds": "Business",
    "wrong_pin": "Business",
}
ROUTABLE = ["bank_server_down", "route_timeout"]


def simulate(
    benchmark: pd.DataFrame, seed: int = 42, suppression: float = 0.25
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Return observed attempts, merchant dimensions, planting truth and counts."""
    rng = np.random.default_rng(seed)
    merchant_count, intent_count = 500, 205_000
    intensity = rng.lognormal(0, 0.65, merchant_count)
    merchants = pd.DataFrame(
        {
            "merchant_id": np.arange(1, merchant_count + 1),
            "city": rng.choice(CITIES, merchant_count),
            "category": rng.choice(
                ["Food", "Grocery", "Retail", "Services"], merchant_count
            ),
            "size_tier": pd.qcut(intensity, 3, labels=["Small", "Medium", "Large"]),
        }
    )
    merchant = rng.choice(merchant_count, intent_count, p=intensity / intensity.sum())
    bank = rng.choice(len(BANKS), intent_count, p=[0.40, 0.30, 0.20, 0.10])
    hours = np.arange(24)
    hour_weights = 0.28 + np.exp(-((hours - 19) / 4.0) ** 2)
    duration = (END - START).days * DAY
    second = (
        rng.integers(0, duration // DAY, intent_count) * DAY
        + rng.choice(hours, intent_count, p=hour_weights / hour_weights.sum()) * 3600
        + rng.integers(0, 3600, intent_count)
    )
    amount = np.rint(rng.lognormal(5.5, 1, intent_count) * 100).astype("int64")
    amount = amount.clip(min=1)
    business = benchmark["business_pct"].to_numpy()[bank] / 100
    technical = benchmark["technical_pct"].to_numpy()[bank] / 100
    # Hour stress applies to route timeouts. Incident overrides are additional stress.
    technical = technical * np.where(second // 3600 % 24 >= 18, 1.25, 1.0)
    bank_incident = np.zeros(intent_count, dtype=bool)
    merchant_incident = np.zeros_like(bank_incident)
    bank_buckets = [np.flatnonzero(bank == key) for key in range(len(BANKS))]
    merchant_buckets = pd.Series(np.arange(intent_count)).groupby(merchant).indices
    for key, start in zip(
        rng.integers(len(BANKS), size=40), rng.integers(0, duration, 40), strict=True
    ):
        members = bank_buckets[key]
        times = second[members]
        bank_incident[members[(times >= start) & (times < start + 7200)]] = True
    for key, start in zip(
        rng.integers(merchant_count, size=300),
        rng.integers(0, duration, 300),
        strict=True,
    ):
        members = merchant_buckets.get(key, np.empty(0, dtype=int))
        times = second[members]
        merchant_incident[members[(times >= start) & (times < start + DAY)]] = True

    choice = rng.random(intent_count)
    tech_limit = np.where(merchant_incident | bank_incident, 0.65, technical)
    first_reason = np.select(
        [
            (choice < tech_limit) & merchant_incident,
            (choice < tech_limit) & bank_incident,
            choice < tech_limit,
            choice < tech_limit + business * 0.62,
            choice < tech_limit + business,
        ],
        [
            "merchant_connection",
            "bank_server_down",
            "route_timeout",
            "insufficient_funds",
            "wrong_pin",
        ],
        default="approved",
    )
    initial = pd.DataFrame(
        {
            "payment_ref": np.arange(1, intent_count + 1),
            "merchant_id": merchant + 1,
            "bank_name": np.array(BANKS)[bank],
            "amount_paise": amount,
            "second": second,
            "failure_reason": first_reason,
            "attempt_no": 1,
        }
    )
    retryable = (first_reason != "approved") & (second + 45 < duration)
    retry_probability = np.where(np.isin(first_reason, ROUTABLE), 0.60, 0.22)
    retry_mask = retryable & (rng.random(intent_count) < retry_probability)
    retry = initial.loc[retry_mask].copy()
    retry["second"] += 45
    retry["attempt_no"] = 2
    recovery = retry["failure_reason"].map(
        {
            "bank_server_down": 0.35,
            "route_timeout": 0.72,
            "merchant_connection": 0.22,
            "insufficient_funds": 0.50,
            "wrong_pin": 0.76,
        }
    )
    retry.loc[rng.random(len(retry)) < recovery, "failure_reason"] = "approved"
    candidates = pd.concat([initial, retry], ignore_index=True).sort_values(
        ["second", "payment_ref", "attempt_no"], ignore_index=True
    )
    candidates.insert(0, "transaction_id", np.arange(1, len(candidates) + 1))
    failed = candidates["failure_reason"].ne("approved")
    merchant_key = candidates["merchant_id"]
    successful_group = (~failed).groupby(merchant_key).cumsum()
    run_position = failed.groupby([merchant_key, successful_group]).cumsum()
    trigger = candidates.loc[run_position.eq(3)].drop_duplicates("merchant_id")
    draws = rng.random(len(trigger))
    planted = trigger.loc[draws < suppression, ["merchant_id", "transaction_id"]]
    cutoff = merchant_key.map(planted.set_index("merchant_id")["transaction_id"])
    keep = cutoff.isna() | candidates["transaction_id"].le(cutoff)
    observed = candidates.loc[keep].copy()
    observed["created_at"] = START + pd.to_timedelta(observed.pop("second"), unit="s")
    observed["payment_status"] = np.where(
        observed["failure_reason"].eq("approved"), "SUCCESS", "FAILED"
    )
    observed["city"] = merchant_key.loc[keep].map(
        merchants.set_index("merchant_id")["city"]
    )
    observed.loc[observed["payment_status"].eq("SUCCESS"), "failure_reason"] = None
    counts = {
        "candidate_payments": intent_count,
        "candidate_attempts": len(candidates),
        "suppressed_attempts": int((~keep).sum()),
        "planted_merchants": len(planted),
        "bank_incident_intents": int(bank_incident.sum()),
        "merchant_incident_intents": int(merchant_incident.sum()),
    }
    return observed, merchants, planted, counts


def read_benchmark(path: Path) -> pd.DataFrame:
    """Read the four published rows with basic range and rounding checks."""
    data = pd.read_csv(path)
    rates = data[["approval_pct", "business_pct", "technical_pct"]]
    if (
        len(data) != len(BANKS)
        or not data["bank"].is_unique
        or not rates.stack().between(0, 100).all()
        or not np.allclose(rates.sum(axis=1), 100, atol=0.021)
        or not data["volume_million"].gt(0).all()
    ):
        raise ValueError("NPCI rate snapshot failed its range or rounding checks")
    return data
