"""Phase 2 deliverable: dirty-air filtering, before vs. after.

For each race, fits a degradation curve two ways - once using every clean
lap (Phase 1's approach) and once using only clean-air laps (Phase 2's
traffic-filtered approach) - and plots both so the effect of the filter is
visible directly.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from degradation import fit_degradation_curves, fit_fuel_effect, get_clean_laps, load_race_session
from traffic_filter import classify_laps

REPORT_PATH = Path("reports/phase2_traffic_filter_comparison.png")
COMPOUND_COLORS = {"SOFT": "#e34948", "MEDIUM": "#eda100", "HARD": "#c9c8c0"}
MAX_TYRE_AGE = 35  # laps, just for drawing the curves over a sensible range

RACES = [
    (1, "Australian GP"),
    (3, "Japanese GP"),
    (8, "Austrian GP"),
]


def fit_both_curve_sets(round_number: int):
    """Return (unfiltered_curves, filtered_curves, pct_clean_air) for a race."""
    session = load_race_session(round_number)
    clean_laps = get_clean_laps(session)
    fuel_slope = fit_fuel_effect(clean_laps)

    unfiltered = fit_degradation_curves(clean_laps, fuel_slope)

    classified = classify_laps(clean_laps, round_number)
    clean_air_only = classified[classified["IsCleanAir"]]
    filtered = fit_degradation_curves(clean_air_only, fuel_slope)

    pct_clean_air = classified["IsCleanAir"].mean()
    return unfiltered, filtered, pct_clean_air


def plot_comparison(results: list[tuple[str, dict, dict, float]]) -> plt.Figure:
    fig, axes = plt.subplots(1, len(results), figsize=(5 * len(results), 4.5), sharey=False)

    tyre_age = np.arange(0, MAX_TYRE_AGE)
    for ax, (race_name, unfiltered, filtered, pct_clean) in zip(axes, results):
        for compound, color in COMPOUND_COLORS.items():
            if compound in unfiltered:
                curve = unfiltered[compound]
                ax.plot(
                    tyre_age, curve.intercept + curve.slope * tyre_age,
                    color=color, linestyle="--", linewidth=1.5, alpha=0.55,
                )
            if compound in filtered:
                curve = filtered[compound]
                ax.plot(
                    tyre_age, curve.intercept + curve.slope * tyre_age,
                    color=color, linestyle="-", linewidth=2.2, label=compound,
                )
        ax.set_title(f"{race_name}\n({pct_clean:.0%} of laps were clean air)")
        ax.set_xlabel("Tyre age (laps)")
        ax.set_ylabel("Predicted lap time (s)")
        ax.legend(fontsize=8, loc="upper left")

    # Two dummy lines just to explain the line-style meaning once, outside the axes.
    fig.legend(
        handles=[
            plt.Line2D([0], [0], color="#52514e", linestyle="--", alpha=0.55, label="All clean laps (unfiltered)"),
            plt.Line2D([0], [0], color="#52514e", linestyle="-", linewidth=2.2, label="Clean-air laps only (filtered)"),
        ],
        loc="lower center", ncol=2, fontsize=9, frameon=False,
        bbox_to_anchor=(0.5, -0.02),
    )

    fig.suptitle("Phase 2 - Effect of dirty-air filtering on tyre degradation curves")
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    return fig


if __name__ == "__main__":
    results = []
    for round_number, race_name in RACES:
        unfiltered, filtered, pct_clean = fit_both_curve_sets(round_number)
        results.append((race_name, unfiltered, filtered, pct_clean))

        print(f"\n{race_name} ({pct_clean:.1%} clean air):")
        for compound in COMPOUND_COLORS:
            if compound not in unfiltered or compound not in filtered:
                continue
            u, f = unfiltered[compound], filtered[compound]
            print(
                f"  {compound:<8} unfiltered: {u.intercept:6.2f}s +{u.slope:.4f}/lap  |  "
                f"filtered: {f.intercept:6.2f}s +{f.slope:.4f}/lap"
            )

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig = plot_comparison(results)
    fig.savefig(REPORT_PATH, dpi=150)
    print(f"\nChart written: {REPORT_PATH}")
