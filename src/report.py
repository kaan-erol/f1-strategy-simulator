"""Phase 1 deliverable: actual vs. optimal strategy comparison chart.

Extracts the real strategy used by a given driver, simulates it with our
model, finds the model's optimal strategy for the same race, and renders
both as a single comparison figure.
"""
from pathlib import Path

import matplotlib.pyplot as plt

from degradation import fit_degradation_curves, fit_fuel_effect, get_clean_laps, load_race_session
from optimizer import find_optimal_strategy
from simulation import Stint, Strategy, estimate_pit_loss, simulate_strategy

REPORT_PATH = Path("reports/phase1_australia_strategy_comparison.png")
DRIVER = "RUS"  # race winner - used as the actual-strategy case study

# Real tyre colors, used for readability by anyone who follows F1 - each
# segment is also direct-labeled, so identity never depends on color alone.
COMPOUND_COLORS = {"SOFT": "#e34948", "MEDIUM": "#eda100", "HARD": "#c9c8c0"}


def extract_actual_strategy(session, driver: str) -> Strategy:
    """Reconstruct the stint-by-stint strategy a driver actually raced.

    Groups all of the driver's laps (not just the "clean" ones used for
    fitting) by FastF1's Stint number, since every lap - including pit
    in/out laps - counts toward how long a tyre was actually used.
    """
    driver_laps = session.laps[session.laps["Driver"] == driver]
    stints = (
        driver_laps.groupby("Stint")
        .agg(Compound=("Compound", "first"), Laps=("LapNumber", "count"))
        .sort_index()
    )
    return [Stint(row.Compound, int(row.Laps)) for row in stints.itertuples()]


def plot_comparison(
    actual: Strategy,
    actual_time: float,
    optimal: Strategy,
    optimal_time: float,
    driver: str,
    race_name: str = "Australian GP",
) -> plt.Figure:
    fig, (ax_stints, ax_time) = plt.subplots(
        2, 1, figsize=(9, 4.5), height_ratios=[2, 1]
    )

    # --- top: stint timeline, actual vs optimal ---
    rows = [("Optimal", optimal), (f"Actual ({driver})", actual)]
    for row_index, (label, strategy) in enumerate(rows):
        lap = 0
        for stint in strategy:
            ax_stints.broken_barh(
                [(lap, stint.laps)],
                (row_index - 0.4, 0.8),
                facecolors=COMPOUND_COLORS[stint.compound],
                edgecolors="white",
                linewidth=1,
            )
            ax_stints.text(
                lap + stint.laps / 2,
                row_index,
                f"{stint.compound}\n{stint.laps} laps",
                ha="center",
                va="center",
                fontsize=8,
            )
            lap += stint.laps

    ax_stints.set_yticks(range(len(rows)))
    ax_stints.set_yticklabels([label for label, _ in rows])
    ax_stints.set_xlabel("Lap number")
    ax_stints.set_title(f"{race_name}: actual vs. model-optimal strategy")
    ax_stints.set_xlim(0, sum(s.laps for s in actual))

    # --- bottom: total predicted race time ---
    # Same top-to-bottom order as the stint timeline above (Actual on top,
    # Optimal below) - matplotlib's barh draws the first item at the bottom,
    # so the list order here is reversed relative to that visual order.
    labels = ["Optimal", f"Actual ({driver})"]
    times_min = [optimal_time / 60, actual_time / 60]
    bars = ax_time.barh(labels, times_min, color=["#2a78d6", "#898781"])
    ax_time.set_xlabel("Predicted total race time (min)")
    ax_time.set_xlim(min(times_min) - 0.3, max(times_min) + 0.3)
    for bar, t in zip(bars, times_min):
        ax_time.text(
            bar.get_width() - 0.03,
            bar.get_y() + bar.get_height() / 2,
            f"{t:.2f} min",
            ha="right",
            va="center",
            color="white",
            fontsize=9,
        )

    delta_s = actual_time - optimal_time
    fig.text(
        0.5,
        0.01,
        f"Model estimate: the optimal strategy would have been "
        f"{delta_s:.1f}s faster than the actual strategy (green-flag pace only).",
        ha="center",
        fontsize=9,
        color="#52514e",
    )

    fig.tight_layout(rect=(0, 0.05, 1, 1))
    return fig


if __name__ == "__main__":
    session = load_race_session()
    clean_laps = get_clean_laps(session)
    fuel_slope = fit_fuel_effect(clean_laps)
    curves = fit_degradation_curves(clean_laps, fuel_slope)
    pit_loss = estimate_pit_loss(session)
    total_laps = session.total_laps

    actual_strategy = extract_actual_strategy(session, DRIVER)
    actual_time = simulate_strategy(actual_strategy, fuel_slope, curves, pit_loss)

    optimal_strategy, optimal_time = find_optimal_strategy(
        total_laps, fuel_slope, curves, pit_loss
    )

    print(f"Actual strategy ({DRIVER}): {actual_strategy}")
    print(f"  predicted time: {actual_time:.1f}s ({actual_time / 60:.2f} min)")
    print(f"Optimal strategy: {optimal_strategy}")
    print(f"  predicted time: {optimal_time:.1f}s ({optimal_time / 60:.2f} min)")
    print(f"Delta: {actual_time - optimal_time:.1f}s")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig = plot_comparison(
        actual_strategy, actual_time, optimal_strategy, optimal_time, DRIVER
    )
    fig.savefig(REPORT_PATH, dpi=150)
    print(f"\nChart written: {REPORT_PATH}")
