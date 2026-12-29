"""Fail on any discrepancy in Python and PostgreSQL outputs."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
DATA = ROOT / "data" / "generated"


def frame_check(name: str, sql_rows: list[dict], keys: list[str]) -> int:
    """Compare each row and metric after stable sorting and dtype normalization."""
    expected = pd.read_csv(DATA / f"{name}.csv")
    actual = pd.DataFrame(sql_rows)[expected.columns].copy()
    for column in expected:
        if pd.api.types.is_numeric_dtype(expected[column]):
            actual[column] = pd.to_numeric(actual[column])
    pd.testing.assert_frame_equal(
        expected.sort_values(keys).reset_index(drop=True),
        actual.sort_values(keys).reset_index(drop=True),
        check_dtype=False,
    )
    return len(actual)


def main() -> None:
    """Reconcile aggregate, segment, outcome and financial scenario calculations."""
    sql = json.loads((DATA / "postgres.json").read_text())
    python = json.loads((DOCS / "python-results.json").read_text())
    p = python["synthetic"]
    rollups = {
        7: ("bank", ["bank_name"]),
        5: ("bank_hour", ["bank_name", "hour"]),
        11: ("city", ["city"]),
        13: ("hour", ["hour"]),
        14: ("week", ["week"]),
    }
    checks = {}
    for mask, (name, keys) in rollups.items():
        checks[name] = frame_check(
            name,
            [row for row in sql["reliability"] if row["grouping_mask"] == mask],
            keys,
        )
    checks["failure_reasons"] = frame_check(
        "reason", sql["reasons"], ["failure_reason"]
    )
    checks["matched_pairs"] = frame_check(
        "pairs", sql["matched_pairs"], ["size_tier", "week", "pair_rank"]
    )
    risk = pd.read_csv(DATA / "risk.csv").drop(columns="last_seen")
    pd.testing.assert_frame_equal(
        risk, pd.DataFrame(sql["events"])[risk.columns], check_dtype=False
    )
    checks["risk_events"] = len(risk)
    headline = next(row for row in sql["reliability"] if row["grouping_mask"] == 15)
    assert int(headline["attempts"]) == p["attempts"]
    assert int(headline["successes"]) == p["successful_attempts"]
    assert int(headline["failed_paise"]) == p["failed_attempt_paise"]
    assert np.isclose(float(headline["success_rate"]), p["success_rate"])
    assert int(sql["invalid_retries"]) == 0
    assert all(int(value) == p[key] for key, value in sql["payments"].items())
    for row in sql["scenarios"]:
        assert p["scenario_inr"][str(float(row["rate"]))] == float(row["recoverable_inr"])
        assert p["route_eligible_payments"] == int(row["payments"])
        assert p["route_eligible_paise"] == int(row["paise"])
    for key, value in sql["npci"].items():
        assert np.isclose(python["npcI_observed"][key], float(value))
    out = {
        "status": "passed",
        "engine": sql["engine"],
        "row_matches": checks,
        "additional_checks": [
            "headline counts, rate and integer paise",
            "unique payment totals and settled payments",
            "three route recovery scenarios and eligible principal",
            "four-member NPCI volume and weighted rates",
            "zero invalid retries",
        ],
        "query_benchmark": sql["benchmark"],
    }
    (DOCS / "sql-reconciliation.json").write_text(
        json.dumps(out, indent=2) + "\n", encoding="utf-8"
    )
    print("Python and PostgreSQL reconciliation passed.")


if __name__ == "__main__":
    main()
