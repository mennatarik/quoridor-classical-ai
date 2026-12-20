"""Charts and tables for the report, built from the CSV files written by run_matches.

Usage:
    python -m experiments.plots
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RESULTS_DIR = Path(__file__).resolve().parent / "results"
SUMMARY_CSV = RESULTS_DIR / "match_summary.csv"
CHART_PNG = RESULTS_DIR / "match_win_rates.png"
TABLE_MD = RESULTS_DIR / "match_summary.md"


def load_summary(path: Path = SUMMARY_CSV) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_markdown_table(rows: list[dict[str, str]], path: Path = TABLE_MD) -> None:
    header = "| Pairing | Games | Wins A | Wins B | Draws | Win rate (A) | Target | Meets target | Mean plies |"
    divider = "|---|---|---|---|---|---|---|---|---|"
    lines = [header, divider]
    for row in rows:
        lines.append(
            "| {pairing} | {games} | {wins_a} | {wins_b} | {draws} | {win_rate_a} | "
            "{target} | {meets_target} | {mean_plies} |".format(**row)
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def plot_win_rates(rows: list[dict[str, str]], path: Path = CHART_PNG) -> None:
    labels = [row["pairing"] for row in rows]
    rates = [float(row["win_rate_a"]) * 100 for row in rows]

    fig, ax = plt.subplots(figsize=(9, 4.5))
    bars = ax.bar(labels, rates, color="#3b7ea1")
    ax.axhline(50, color="grey", linestyle=":", linewidth=1, label="50% (even)")

    for row, bar in zip(rows, bars):
        if row["target"]:
            target = float(row["target"]) * 100
            ax.hlines(target, bar.get_x(), bar.get_x() + bar.get_width(), colors="red", linewidth=2)

    ax.set_ylabel("Win rate of first-named AI (%)")
    ax.set_ylim(0, 105)
    ax.set_title("AI tier match results (red lines: strength targets)")
    ax.legend(loc="lower right")
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    rows = load_summary()
    plot_win_rates(rows)
    write_markdown_table(rows)
    print(f"Wrote {CHART_PNG} and {TABLE_MD}")


if __name__ == "__main__":
    main()
