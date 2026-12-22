"""Charts and tables for the report, built from the CSV files in experiments/results.

Usage:
    python -m experiments.plots
"""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RESULTS_DIR = Path(__file__).resolve().parent / "results"
SUMMARY_CSV = RESULTS_DIR / "match_summary.csv"
PRUNING_CSV = RESULTS_DIR / "benchmark_pruning.csv"
DEEPENING_CSV = RESULTS_DIR / "benchmark_deepening.csv"
CHART_PNG = RESULTS_DIR / "match_win_rates.png"
TABLE_MD = RESULTS_DIR / "match_summary.md"
PRUNING_PNG = RESULTS_DIR / "benchmark_pruning.png"
DEEPENING_PNG = RESULTS_DIR / "benchmark_deepening.png"

BLUE = "#2f6f9f"
ORANGE = "#d9822b"


def load_summary(path: Path = SUMMARY_CSV) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _percent(value: str) -> str:
    return f"{float(value):.0%}" if value else ""


def write_markdown_table(rows: list[dict[str, str]], path: Path = TABLE_MD) -> None:
    lines = [
        "| Pairing (A vs B) | Games | A wins | B wins | Draws | A win rate | 95% CI | Target | Met | Mean plies |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        met = {"True": "yes", "False": "no"}.get(row["meets_target"], "")
        target = f"≥ {_percent(row['target'])}" if row["target"] else ""
        lines.append(
            f"| {row['pairing']} | {row['games']} | {row['wins_a']} | {row['wins_b']} "
            f"| {row['draws']} | {_percent(row['win_rate_a'])} "
            f"| {_percent(row['ci_low'])} to {_percent(row['ci_high'])} "
            f"| {target} | {met} | {row['mean_plies']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _save(fig, path: Path) -> None:
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _clean_axes(ax) -> None:
    ax.spines[["top", "right"]].set_visible(False)


def plot_win_rates(rows: list[dict[str, str]], path: Path = CHART_PNG) -> None:
    rates = [float(row["win_rate_a"]) * 100 for row in rows]
    below = [max(0.0, rate - float(row["ci_low"]) * 100) for rate, row in zip(rates, rows)]
    above = [max(0.0, float(row["ci_high"]) * 100 - rate) for rate, row in zip(rates, rows)]

    fig, ax = plt.subplots(figsize=(9, 4.8))
    bars = ax.bar(
        [row["pairing"] for row in rows],
        rates,
        width=0.6,
        color=BLUE,
        yerr=[below, above],
        ecolor="#444444",
        capsize=4,
    )
    ax.axhline(50, color="grey", linestyle=":", linewidth=1, label="Even (50%)")
    target_label = "Target"
    for row, bar, rate in zip(rows, bars, rates):
        ax.text(bar.get_x() + 0.03, rate + 1.5, f"{rate:.0f}%", ha="left", fontsize=10)
        if row["target"]:
            ax.hlines(
                float(row["target"]) * 100,
                bar.get_x() - 0.08,
                bar.get_x() + bar.get_width() + 0.08,
                colors=ORANGE,
                linewidth=2.5,
                label=target_label,
            )
            target_label = "_nolegend_"
    ax.set_ylabel("Win rate of first-named AI (%)")
    ax.set_ylim(0, 110)
    ax.set_yticks(range(0, 101, 20))
    ax.set_title(f"Match results, {rows[0]['games']} games per pairing (bars: 95% CI)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, frameon=False)
    _clean_axes(ax)
    _save(fig, path)


def plot_pruning(rows: list[dict[str, str]], path: Path = PRUNING_PNG) -> None:
    totals: dict[int, list[int]] = defaultdict(lambda: [0, 0, 0])
    for row in rows:
        entry = totals[int(row["depth"])]
        entry[0] += int(row["minimax_nodes"])
        entry[1] += int(row["alphabeta_nodes"])
        entry[2] += 1
    depths = sorted(totals)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    for offset, column, label, color in (
        (-0.2, 0, "Without pruning", ORANGE),
        (0.2, 1, "Alpha-beta pruning", BLUE),
    ):
        means = [totals[depth][column] / totals[depth][2] for depth in depths]
        bars = ax.bar([d + offset for d in depths], means, width=0.36, label=label, color=color)
        ax.bar_label(bars, fmt="{:,.0f}", padding=2, fontsize=9)
    ax.set_yscale("log")
    ax.set_xticks(depths)
    ax.set_xlabel("Search depth (plies)")
    ax.set_ylabel("Mean nodes per position (log scale)")
    ax.set_title("Nodes searched with and without pruning")
    ax.legend(frameon=False, loc="upper left")
    _clean_axes(ax)
    _save(fig, path)


def plot_deepening(rows: list[dict[str, str]], path: Path = DEEPENING_PNG) -> None:
    depths: dict[float, list[int]] = defaultdict(list)
    for row in rows:
        depths[float(row["time_limit_s"])].append(int(row["depth_completed"]))
    limits = sorted(depths)

    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    means = [sum(depths[limit]) / len(depths[limit]) for limit in limits]
    bars = ax.bar([f"{limit:g} s" for limit in limits], means, width=0.5, color=BLUE)
    ax.bar_label(bars, fmt="{:.1f}", padding=2)
    ax.set_xlabel("Time limit per move")
    ax.set_ylabel("Mean depth completed (plies)")
    ax.set_title("Iterative deepening: depth reached by Hard")
    ax.margins(y=0.15)
    _clean_axes(ax)
    _save(fig, path)


def main() -> None:
    made = []
    if SUMMARY_CSV.exists():
        rows = load_summary()
        plot_win_rates(rows)
        write_markdown_table(rows)
        made += [CHART_PNG, TABLE_MD]
    if PRUNING_CSV.exists():
        plot_pruning(load_summary(PRUNING_CSV))
        made.append(PRUNING_PNG)
    if DEEPENING_CSV.exists():
        plot_deepening(load_summary(DEEPENING_CSV))
        made.append(DEEPENING_PNG)
    if not made:
        raise SystemExit("No results yet. Run experiments.run_matches first.")
    for path in made:
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
