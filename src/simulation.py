"""Phase 1: strategy simulation engine.

Converts a candidate pit strategy into a predicted total race time, using
the fuel-effect and per-compound degradation curves fit in degradation.py.
"""
from dataclasses import dataclass

import pandas as pd

from degradation import (
    DegradationCurve,
    fit_degradation_curves,
    fit_fuel_effect,
    get_clean_laps,
    load_race_session,
)


@dataclass
class Stint:
    compound: str
    laps: int  # number of laps run on this tyre before the next stop (or race end)


Strategy = list[Stint]


def estimate_pit_loss(session) -> float:
    """Estimate the track-average time cost of a single pit stop (seconds).

    Compares each pit in-lap + out-lap pair to twice the average green-flag
    lap time. Only stops where both laps happened entirely under green flag
    are used - stops taken during VSC/safety car are a different physical
    situation (the whole field is already slow, so the "cost" of pitting is
    much smaller) and would badly skew a single track-average number.
    A single track-average value is used rather than team-specific pit
    times, per the project brief (team pit-crew differences are out of scope).
    """
    laps = session.laps
    avg_green_lap = (
        get_clean_laps(session)["LapTime"].dt.total_seconds().mean()
    )

    losses = []
    for _, in_lap in laps[laps["PitInTime"].notna()].iterrows():
        if in_lap["TrackStatus"] != "1" or pd.isna(in_lap["LapTime"]):
            continue
        out_laps = laps[
            (laps["DriverNumber"] == in_lap["DriverNumber"])
            & (laps["LapNumber"] == in_lap["LapNumber"] + 1)
            & laps["PitOutTime"].notna()
        ]
        if out_laps.empty:
            continue
        out_lap = out_laps.iloc[0]
        if out_lap["TrackStatus"] != "1" or pd.isna(out_lap["LapTime"]):
            continue

        in_s = in_lap["LapTime"].total_seconds()
        out_s = out_lap["LapTime"].total_seconds()
        losses.append((in_s + out_s) - 2 * avg_green_lap)

    if not losses:
        raise ValueError(
            "No pit stop in this race happened entirely under green flag - "
            "can't estimate a green-flag pit loss from this session's data."
        )
    return sum(losses) / len(losses)


def predict_lap_time(
    compound: str,
    tyre_age: int,
    lap_number: int,
    fuel_slope: float,
    curves: dict[str, DegradationCurve],
) -> float:
    """Predict a single lap's time in seconds.

    Combines the compound's degradation curve (pace-adjusted, fuel-free)
    with the fuel effect for this point in the race. This is the inverse of
    degradation.apply_fuel_correction: that function strips the fuel effect
    out of a real lap time, this one adds it back onto a predicted one.
    """
    curve = curves[compound]
    pace_adjusted_time = curve.intercept + curve.slope * tyre_age
    return pace_adjusted_time + fuel_slope * lap_number


def simulate_strategy(
    strategy: Strategy,
    fuel_slope: float,
    curves: dict[str, DegradationCurve],
    pit_loss: float,
) -> float:
    """Return the predicted total race time (seconds) for a strategy."""
    total_seconds = 0.0
    lap_number = 1
    for stint_index, stint in enumerate(strategy):
        for tyre_age in range(stint.laps):
            total_seconds += predict_lap_time(
                stint.compound, tyre_age, lap_number, fuel_slope, curves
            )
            lap_number += 1
        if stint_index < len(strategy) - 1:
            total_seconds += pit_loss
    return total_seconds


if __name__ == "__main__":
    session = load_race_session()
    clean_laps = get_clean_laps(session)
    fuel_slope = fit_fuel_effect(clean_laps)
    curves = fit_degradation_curves(clean_laps, fuel_slope)
    pit_loss = estimate_pit_loss(session)

    print(f"Total race laps: {session.total_laps}")
    print(f"Estimated pit loss: {pit_loss:.2f}s")

    # Smoke test: a plausible 1-stop strategy for a 58-lap race.
    example_strategy = [Stint("MEDIUM", 28), Stint("HARD", 30)]
    total = simulate_strategy(example_strategy, fuel_slope, curves, pit_loss)
    print(f"\nExample strategy: {example_strategy}")
    print(f"Predicted total race time: {total:.1f}s ({total / 60:.2f} min)")
