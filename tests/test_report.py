from types import SimpleNamespace

import pandas as pd

from report import extract_actual_strategy
from simulation import Stint


def test_extract_actual_strategy_groups_consecutive_laps_by_stint():
    laps = pd.DataFrame(
        {
            "Driver": ["HAM"] * 6,
            "Stint": [1, 1, 1, 2, 2, 2],
            "Compound": ["MEDIUM", "MEDIUM", "MEDIUM", "HARD", "HARD", "HARD"],
            "LapNumber": [1, 2, 3, 4, 5, 6],
        }
    )
    session = SimpleNamespace(laps=laps)
    strategy = extract_actual_strategy(session, "HAM")
    assert strategy == [Stint("MEDIUM", 3), Stint("HARD", 3)]


def test_extract_actual_strategy_filters_to_the_requested_driver():
    laps = pd.DataFrame(
        {
            "Driver": ["HAM", "VER"],
            "Stint": [1, 1],
            "Compound": ["MEDIUM", "SOFT"],
            "LapNumber": [1, 1],
        }
    )
    session = SimpleNamespace(laps=laps)
    strategy = extract_actual_strategy(session, "VER")
    assert strategy == [Stint("SOFT", 1)]


def test_extract_actual_strategy_counts_pit_in_out_laps_toward_stint_length():
    # extract_actual_strategy deliberately uses every lap (not just the
    # "clean" ones used for fitting), since a pit in/out lap still counts
    # toward how long a tyre was actually run.
    laps = pd.DataFrame(
        {
            "Driver": ["HAM"] * 4,
            "Stint": [1, 1, 2, 2],
            "Compound": ["MEDIUM", "MEDIUM", "HARD", "HARD"],
            "LapNumber": [1, 2, 3, 4],
        }
    )
    session = SimpleNamespace(laps=laps)
    strategy = extract_actual_strategy(session, "HAM")
    assert strategy[0].laps == 2
    assert strategy[1].laps == 2
