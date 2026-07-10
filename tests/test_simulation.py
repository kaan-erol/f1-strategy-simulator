import pytest

from degradation import DegradationCurve
from simulation import Stint, predict_lap_time, simulate_strategy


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
