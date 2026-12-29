"""Run generation, validation and export from the repository root."""

import argparse
import json
import logging
from pathlib import Path
from time import perf_counter

from .analyze import benchmark_npci, summarize
from .export import SQL_COLUMNS, configure_dashboard, export_model
from .simulate import read_benchmark, simulate
from .transform import clean

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    """Run the deterministic pipeline and write evidence assets."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configure-dashboard", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    started = perf_counter()
    benchmark = read_benchmark(ROOT / "data" / "npci_aug2025.csv")
    raw, merchants, planted, generation = simulate(benchmark)
    rows, profile = clean(raw, merchants)
    metrics, detail = summarize(rows, merchants)
    logging.info("Validated %s attempts across %s merchants", len(rows), len(merchants))
    out = ROOT / "data" / "generated"
    out.mkdir(parents=True, exist_ok=True)
    raw.to_csv(out / "raw_attempts.csv", index=False)
    planted.to_csv(out / "simulation_truth.csv", index=False)
    merchants.to_csv(out / "merchants.csv", index=False)
    rows.to_csv(out / "transactions.csv", columns=SQL_COLUMNS, index=False)
    for name, frame in detail.items():
        frame.to_csv(out / f"{name}.csv", index=False)
    export_model(ROOT / "dashboard" / "data", rows, merchants, detail)
    if args.configure_dashboard:
        configure_dashboard(ROOT)
    evidence = {
        "simulation": generation,
        "quality": profile,
        "npcI_observed": benchmark_npci(benchmark),
        "synthetic": metrics,
        "wall_seconds_including_exports": round(perf_counter() - started, 3),
    }
    (ROOT / "docs" / "python-results.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    logging.info("Generated reliability, merchant-risk and route scenario outputs")


if __name__ == "__main__":
    main()
