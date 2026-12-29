"""Export analytical results and compact Power BI star-schema inputs."""

from pathlib import Path

import pandas as pd

from .simulate import END, REASONS, START

SQL_COLUMNS = [
    "transaction_id", "payment_ref", "merchant_id", "bank_name", "amount_paise",
    "failure_reason", "attempt_no", "created_at", "payment_status", "city",
    "failure_class", "elapsed", "date_key", "hour", "week", "route_eligible",
]


def export_model(
    folder: Path, attempts: pd.DataFrame, merchants: pd.DataFrame,
    details: dict[str, pd.DataFrame],
) -> None:
    """Write dimensions and additive facts at their documented grains."""
    folder.mkdir(parents=True, exist_ok=True)
    fact = attempts[[
        "merchant_id", "date_key", "hour", "bank_name", "failure_reason",
        "amount_paise",
    ]].copy()
    fact["payment_terminal"] = (~attempts["payment_ref"].duplicated(keep="last")).astype(int)
    fact["eligible"] = fact["payment_terminal"] * attempts["route_eligible"]
    fact["recovery_paise"] = fact["amount_paise"] * fact.pop("eligible")
    fact.to_csv(folder / "FactAttempt.csv", index=False)
    merchants.to_csv(folder / "DimMerchant.csv", index=False)
    dates = pd.Series(pd.date_range(START, END, inclusive="left"))
    pd.DataFrame(
        {
            "date_key": dates.dt.strftime("%Y%m%d").astype(int),
            "date": dates.dt.strftime("%Y-%m-%d"),
            "week_start": (START + pd.to_timedelta((dates - START).dt.days // 7 * 7, unit="D")).dt.strftime("%Y-%m-%d"),
        }
    ).to_csv(folder / "DimDate.csv", index=False)
    attempts[["bank_name"]].drop_duplicates().sort_values("bank_name").to_csv(
        folder / "DimBank.csv", index=False
    )
    pd.DataFrame(REASONS.items(), columns=["failure_reason", "failure_class"]).to_csv(
        folder / "DimReason.csv", index=False
    )
    details["risk"][["merchant_id", "date_key", "mature", "quiet", "last_seen"]].to_csv(
        folder / "FactRisk.csv", index=False
    )
    details["pairs"].to_csv(folder / "MatchedPairs.csv", index=False)


def configure_dashboard(project: Path) -> None:
    """Point the editable local PBIP at generated CSVs."""
    expression = (
        project / "dashboard" / "UPI.SemanticModel" / "definition" / "expressions.tmdl"
    )
    if not expression.exists():
        raise FileNotFoundError("Open a complete copy of the project before configuring PBIP")
    folder = str((project / "dashboard" / "data").resolve()).replace('"', '""')
    expression.write_text(
        f'expression DataFolder = "{folder}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n',
        encoding="utf-8",
    )
