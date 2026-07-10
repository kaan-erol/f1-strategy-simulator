import pandas as pd
import pytest

from degradation import apply_fuel_correction, fit_degradation_curves, fit_fuel_effect

TRUE_FUEL_SLOPE = -0.04
TRUE_TYRE_SLOPE = 0.08
BASE_TIME = 90.0


def _synthetic_clean_laps():
    """Laps for 3 drivers who each pit once, on a different lap.

    Staggering the pit laps is what lets fit_fuel_effect separate the fuel
    trend (tied to LapNumber) from the tyre-wear trend (tied to TyreLife,
    which resets at each driver's own pit lap) - the same mechanism the
    real fitting relies on across a real field of 20 drivers.
    """
    rows = []
    pit_laps = {"D1": 8, "D2": 12, "D3": 16}
    total_laps = 20
    for driver, pit_lap in pit_laps.items():
        tyre_age = 0
        for lap in range(1, total_laps + 1):
            if lap == pit_lap + 1:
                tyre_age = 0
            lap_time = BASE_TIME + TRUE_TYRE_SLOPE * tyre_age + TRUE_FUEL_SLOPE * lap
            rows.append(
                {
                    "Driver": driver,
                    "DriverNumber": driver,
                    "LapNumber": lap,
                    "TyreLife": tyre_age,
                    "Compound": "MEDIUM",
                    "LapTime": pd.Timedelta(seconds=lap_time),
                }
            )
            tyre_age += 1
    return pd.DataFrame(rows)


def test_fit_fuel_effect_recovers_known_slope():
    laps = _synthetic_clean_laps()
    fuel_slope = fit_fuel_effect(laps)
    assert fuel_slope == pytest.approx(TRUE_FUEL_SLOPE, abs=1e-6)


def test_fit_degradation_curves_recovers_known_slope():
    laps = _synthetic_clean_laps()
    fuel_slope = fit_fuel_effect(laps)
    curves = fit_degradation_curves(laps, fuel_slope)
    # Not an exact recovery like the fuel slope above: fit_degradation_curves
    # also re-centers each driver on the field mean (see degradation.py's
    # _remove_driver_pace_offset), and since the 3 synthetic drivers pit at
    # different laps, they each average out a slightly different mix of
    # tyre ages - that's a real, expected source of small deviation, not a
    # bug, so this tolerance is deliberately looser than the fuel-slope test.
    assert curves["MEDIUM"].slope == pytest.approx(TRUE_TYRE_SLOPE, rel=0.05)


def test_apply_fuel_correction_removes_lap_number_trend():
    laps = pd.DataFrame(
        {
            "LapNumber": [1, 2, 3],
            "LapTime": [
                pd.Timedelta(seconds=90.0),
                pd.Timedelta(seconds=89.9),
                pd.Timedelta(seconds=89.8),
            ],
        }
    )
    corrected = apply_fuel_correction(laps, fuel_slope=-0.1)
    assert corrected.tolist() == pytest.approx([90.1, 90.1, 90.1])


def test_fit_degradation_curves_floors_negative_slope_at_zero():
    # Regression test: a tyre can't get faster with age. These points fit
    # a slightly negative raw slope (-0.011, verified by hand) from noise
    # alone - the fitted curve must clip that to 0, not report it as-is.
    # Uncorrected, a strategy optimizer would exploit a negative slope by
    # recommending unrealistically long stints on that compound (this is
    # exactly what happened with MEDIUM in the real Australian GP data).
    noise = [0.0, 0.05, -0.02, -0.08, 0.01]
    rows = [
        {
            "Driver": f"D{driver_idx}",
            "DriverNumber": f"D{driver_idx}",
            "LapNumber": lap,
            "TyreLife": lap - 1,
            "Compound": "HARD",
            "LapTime": pd.Timedelta(seconds=BASE_TIME + noise[lap - 1]),
        }
        for driver_idx in range(2)
        for lap in range(1, 6)
    ]
    laps = pd.DataFrame(rows)
    curves = fit_degradation_curves(laps, fuel_slope=0.0)
    assert curves["HARD"].slope == 0.0
