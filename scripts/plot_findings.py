"""Make README charts from the verified local analysis outputs."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, PercentFormatter
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NAVY, BLUE, AMBER, SLATE = "#172B4D", "#2563EB", "#B45309", "#64748B"


def main() -> None:
    """Render a four-panel evidence figure with counts, units and context."""
    data = ROOT / "data" / "generated"
    summary = json.loads((ROOT / "docs" / "python-results.json").read_text())["synthetic"]
    fig, axes = plt.subplots(2, 2, figsize=(12.8, 7.5), constrained_layout=True)
    fig.set_facecolor("#F4F7FB")
    for ax in axes.flat:
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#DDE4ED")
        ax.tick_params(colors=SLATE, length=0, labelsize=9)
        ax.set_axisbelow(True)

    a, b, c, d = axes.flat
    weeks = pd.read_csv(data / "week.csv")
    weeks["date"] = pd.Timestamp("2026-01-01") + pd.to_timedelta(weeks["week"] * 7, unit="D")
    values = weeks["successes"] / weeks["attempts"]
    a.plot(weeks["date"], values, marker="o", color=BLUE, linewidth=2)
    a.axhline(summary["success_rate"], color=SLATE, linestyle="--", linewidth=1.1)
    a.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=1))
    a.set_title("Weekly attempt success", loc="left", color=NAVY, fontweight="bold")
    a.set_xlabel("Week starting  •  dashed line = 92.43% overall", color=SLATE, fontsize=9)
    a.set_xticks(weeks["date"].iloc[::3], weeks["date"].iloc[::3].dt.strftime("%d %b"))
    a.grid(axis="y", color="#E8EDF4")

    reasons = pd.read_csv(data / "reason.csv").sort_values("attempts")
    reasons["Label"] = reasons["failure_reason"].str.replace("_", " ").str.title()
    b.barh(reasons["Label"], reasons["attempts"], color=[
        AMBER if reason == "Technical" else BLUE for reason in reasons["failure_class"]
    ])
    b.set_xlim(0, 9000)
    for y, count in enumerate(reasons["attempts"]):
        b.text(count + 150, y, f"{count:,}", va="center", color=NAVY)
    b.set_title("Failed attempts by reason", loc="left", color=NAVY, fontweight="bold")
    b.set_xlabel("Attempt count  •  amber denotes technical declines", color=SLATE, fontsize=9)
    b.grid(axis="x", color="#E8EDF4")

    matched = summary["matched_pairs"]
    exposure = summary["quiet_exposed_matched"]
    control = summary["quiet_control_matched"]
    c.bar(["Third failure", "Comparison"], [exposure / matched, control / matched],
          color=[AMBER, BLUE], width=0.46)
    c.set_ylim(0, 0.30)
    c.text(0, exposure / matched + 0.012, f"{exposure} / {matched}", ha="center", color=NAVY)
    c.text(1, 0.012, f"{control} / {matched}", ha="center", color=NAVY)
    c.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    c.set_title("Seven-day inactivity in matched merchants", loc="left", color=NAVY, fontweight="bold")
    c.set_xlabel("One mature index per matched merchant", color=SLATE, fontsize=9)
    c.grid(axis="y", color="#E8EDF4")

    scenario = summary["scenario_inr"]
    rates = [f"{float(rate):.0%}" for rate in scenario]
    amounts = list(scenario.values())
    d.bar(rates, amounts, color=[SLATE, BLUE, SLATE], width=0.55)
    for x, amount in enumerate(amounts):
        d.text(x, amount + 6000, f"₹{amount:,.0f}", ha="center", color=NAVY)
    d.set_ylim(0, 285000)
    d.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value / 1000:,.0f}k"))
    d.set_title("Gross recoverable principal by assumption", loc="left", color=NAVY, fontweight="bold")
    d.set_xlabel("Recovery assumption  •  scenario value in INR", color=SLATE, fontsize=9)
    d.grid(axis="y", color="#E8EDF4")

    fig.suptitle(
        "UPI reliability and merchant risk | simulated January–March 2026",
        color=NAVY, fontweight="bold", fontsize=17,
    )
    target = ROOT / "images" / "findings.png"
    target.parent.mkdir(exist_ok=True)
    fig.savefig(target, dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    main()
