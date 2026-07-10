from types import SimpleNamespace

import pandas as pd
import pytest

from degradation import DegradationCurve
from simulation import Stint, estimate_pit_loss, predict_lap_time, simulate_strategy


class _FakeLaps(pd.DataFrame):
    """Minimal stand-in for FastF1's Laps class - just enough of
    pick_accurate() for get_clean_laps() to work on a plain DataFrame.
    """

    @property
    def _constructor(self):
        return _FakeLaps

    def pick_accurate(self):
        return self[self["IsAccurate"]]


def _lap(
    driver, lap_number, lap_time_s, track_status, is_accurate,
    pit_in=False, pit_out=False, tyre_life=5,
):
    return {
        "DriverNumber": driver,
        "LapNumber": lap_number,
        "LapTime": pd.Timedelta(seconds=lap_time_s),
        "TrackStatus": track_status,
        "IsAccurate": is_accurate,
        "TyreLife": tyre_life,
        "PitInTime": pd.Timestamp("2026-01-01") if pit_in else pd.NaT,
        "PitOutTime": pd.Timestamp("2026-01-01") if pit_out else pd.NaT,
    }


def test_predict_lap_time_combines_curve_and_fuel_effect():
    curves = {"MEDIUM": DegradationCurve(intercept=90.0, slope=0.05)}
    result = predict_lap_time(
        "MEDIUM", tyre_age=0, lap_number=1, fuel_slope=-0.1, curves=curves
    )
    assert result == pytest.approx(90.0 + 0.05 * 0 + (-0.1) * 1)


def test_predict_lap_time_gets_slower_with_tyre_age():
    curves = {"HARD": DegradationCurve(intercept=90.0, slope=0.1)}
    fresh = predict_lap_time("HARD", tyre_age=0, lap_number=1, fuel_slope=0.0, curves=curves)
    worn = predict_lap_time("HARD", tyre_age=10, lap_number=11, fuel_slope=0.0, curves=curves)
    assert worn > fresh


def test_simulate_strategy_adds_pit_loss_once_per_stop():
    # Flat curves (slope 0) isolate the pit-loss contribution: two 5-lap
    # stints should cost exactly one pit_loss more than a single 10-lap one.
    curves = {
        "MEDIUM": DegradationCurve(intercept=90.0, slope=0.0),
        "HARD": DegradationCurve(intercept=90.0, slope=0.0),
    }
    one_stop = simulate_strategy(
        [Stint("MEDIUM", 5), Stint("HARD", 5)], fuel_slope=0.0, curves=curves, pit_loss=25.0
    )
    no_pit_reference = simulate_strategy(
        [Stint("MEDIUM", 10)], fuel_slope=0.0, curves=curves, pit_loss=25.0
    )
    assert one_stop == pytest.approx(no_pit_reference + 25.0)


def test_simulate_strategy_lap_number_is_continuous_across_stints():
    # Tyre age resets each stint, but lap number (and so the fuel effect)
    # must keep counting up across the pit stop, not reset to 1.
    curves = {"MEDIUM": DegradationCurve(intercept=90.0, slope=0.0)}
    total = simulate_strategy(
        [Stint("MEDIUM", 2), Stint("MEDIUM", 2)], fuel_slope=-1.0, curves=curves, pit_loss=0.0
    )
    # laps 1,2,3,4 -> fuel terms -1,-2,-3,-4; base 4*90
    assert total == pytest.approx(4 * 90.0 - 10.0)


def test_estimate_pit_loss_ignores_stops_under_caution():
    # Green-flag laps set a clean 90s baseline. Driver A's stop is under
    # green flag and should be used; driver B's identical-looking stop
    # happens under a "4" (safety car) status and must be excluded, since
    # a caution-period stop isn't representative of a normal strategic cost.
    # Real FastF1 data never marks a pit in/out lap IsAccurate=True (see
    # degradation.get_clean_laps) - both drivers' pit laps are False here
    # too, so the green-flag baseline is built only from their normal laps.
    rows = [
        _lap("A", 1, 90.0, "1", True),
        _lap("A", 2, 90.0, "1", True),
        _lap("A", 3, 100.0, "1", False, pit_in=True),
        _lap("A", 4, 100.0, "1", False, pit_out=True),
        _lap("B", 1, 90.0, "1", True),
        _lap("B", 2, 90.0, "1", True),
        _lap("B", 3, 150.0, "4", False, pit_in=True),
        _lap("B", 4, 150.0, "4", False, pit_out=True),
    ]
    session = SimpleNamespace(laps=_FakeLaps(rows))

    pit_loss = estimate_pit_loss(session)
    # avg green lap = 90.0; A's stop cost = (100+100) - 2*90 = 20.0
    assert pit_loss == pytest.approx(20.0)


def test_estimate_pit_loss_raises_when_no_green_flag_stop_exists():
    rows = [
        _lap("A", 1, 90.0, "1", True),
        _lap("A", 2, 150.0, "4", False, pit_in=True),
        _lap("A", 3, 150.0, "4", False, pit_out=True),
    ]
    session = SimpleNamespace(laps=_FakeLaps(rows))

    with pytest.raises(ValueError):
        estimate_pit_loss(session)
