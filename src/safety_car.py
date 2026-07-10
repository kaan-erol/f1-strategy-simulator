"""Phase 3: safety car / VSC effect on the simulation.

Our fuel/degradation model only understands green-flag racing: it has no
concept of a safety car's mandated slow pace. This module measures how
much that blind spot costs us, using the 2026 British GP's lap-48 safety
car (triggered by a spin) as the test case, and shows a simple correction.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from degradation import fit_degradation_curves, fit_fuel_effect, get_clean_laps, load_race_session
from simulation import predict_lap_time

REPORT_PATH = Path("reports/phase3_britain_safety_car.png")
ROUND_NUMBER = 9  # British GP
DRIVER = "PER"  # did not pit during the safety car window - clean, complete lap data


def is_caution_lap(track_status: str) -> bool:
    """True if any part of the lap was run under yellow/VSC/safety car/red flag.

    TrackStatus is '1' for a lap run entirely under green flag; any other
    value (including combined codes like '124' for a lap that transitioned
    between statuses) means part of the lap was not at racing pace.
    """
    return track_status != "1"


def needs_real_time(lap: pd.Series) -> bool:
    """True for any lap our green-flag degradation model can't predict.

    Two separate, unrelated blind spots, both handled the same way here:
    caution laps (this module's actual subject), and pit in/out laps (a
    pre-existing gap - predict_lap_time has no notion of a pit stop; the
    simulation engine normally adds pit loss as a separate term between
    stints, which this lap-by-lap comparison doesn't do). Mixing them into
    one flag would blur which effect explains how much of the gap to
    actual time, so the caller keeps them separate for reporting.
    """
    return (
        is_caution_lap(lap["TrackStatus"])
        or pd.notna(lap["PitInTime"])
        or pd.notna(lap["PitOutTime"])
    )


def compare_naive_vs_corrected(
    session, driver: str, fuel_slope: float, curves: dict
) -> tuple[float, float, float, pd.DataFrame]:
    """Compare three total-race-time numbers for one driver's actual race.

    - naive: our model applied to every lap, exactly as Phase 1/2 would -
      blind to the safety car, predicting green-flag-equivalent pace even
      for laps run behind the safety car.
    - corrected: the same model, except laps flagged by needs_real_time use
      the real recorded lap time instead of a model prediction - the model
      has no way to predict a safety car's pace or a pit stop's time cost,
      so we don't ask it to for those laps.
    - actual: the real recorded total race time (ground truth).

    Returns (naive_total, corrected_total, actual_total, per_lap_detail).
    """
    laps = (
        session.laps[session.laps["Driver"] == driver]
        .sort_values("LapNumber")
        .reset_index(drop=True)
    )

    rows = []
    naive_total = 0.0
    corrected_total = 0.0
    actual_total = 0.0
    for _, lap in laps.iterrows():
        actual_s = lap["LapTime"].total_seconds()
        predicted_s = predict_lap_time(
            lap["Compound"], lap["TyreLife"], lap["LapNumber"], fuel_slope, curves
        )
        caution = is_caution_lap(lap["TrackStatus"])
        pit_lap = pd.notna(lap["PitInTime"]) or pd.notna(lap["PitOutTime"])

        naive_total += predicted_s
        corrected_total += actual_s if (caution or pit_lap) else predicted_s
        actual_total += actual_s

        rows.append(
            {
                "LapNumber": lap["LapNumber"],
                "Actual": actual_s,
                "Predicted": predicted_s,
                "Caution": caution,
                "PitLap": pit_lap,
            }
        )

    return naive_total, corrected_total, actual_total, pd.DataFrame(rows)


if __name__ == "__main__":
    session = load_race_session(ROUND_NUMBER)
    clean_laps = get_clean_laps(session)
    fuel_slope = fit_fuel_effect(clean_laps)
    curves = fit_degradation_curves(clean_laps, fuel_slope)

    naive_total, corrected_total, actual_total, detail = compare_naive_vs_corrected(
        session, DRIVER, fuel_slope, curves
    )

    n_caution_laps = detail["Caution"].sum()
    n_pit_laps = detail["PitLap"].sum()
    print(f"Driver: {DRIVER}, {len(detail)} laps, "
          f"{n_caution_laps} under caution, {n_pit_laps} pit in/out laps")
    print(f"Actual total time:    {actual_total:8.1f}s ({actual_total / 60:.2f} min)")
    print(f"Naive model total:    {naive_total:8.1f}s "
          f"({naive_total / 60:.2f} min, error {naive_total - actual_total:+.1f}s)")
    print(f"Corrected model total:{corrected_total:8.1f}s "
          f"({corrected_total / 60:.2f} min, error {corrected_total - actual_total:+.1f}s)")
