import pandas as pd

from safety_car import is_caution_lap, needs_real_time


def test_is_caution_lap_false_only_for_pure_green_flag():
    assert is_caution_lap("1") is False


def test_is_caution_lap_true_for_yellow_vsc_sc_and_combined_codes():
    for status in ("2", "4", "6", "7", "124", "167"):
        assert is_caution_lap(status) is True


def test_needs_real_time_flags_caution_laps():
    lap = pd.Series({"TrackStatus": "4", "PitInTime": pd.NaT, "PitOutTime": pd.NaT})
    assert needs_real_time(lap) is True


def test_needs_real_time_flags_pit_laps_even_under_green_flag():
    # Regression test: a pit out-lap can show TrackStatus '1' (pure green)
    # while still being a lap the degradation model can't predict, since
    # it has no notion of pit-lane time loss.
    lap = pd.Series(
        {
            "TrackStatus": "1",
            "PitInTime": pd.NaT,
            "PitOutTime": pd.Timestamp("2026-01-01T12:00:00"),
        }
    )
    assert needs_real_time(lap) is True


def test_needs_real_time_false_for_an_ordinary_green_flag_lap():
    lap = pd.Series({"TrackStatus": "1", "PitInTime": pd.NaT, "PitOutTime": pd.NaT})
    assert needs_real_time(lap) is False
