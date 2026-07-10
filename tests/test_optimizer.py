from math import comb

import pytest

from degradation import DegradationCurve
from optimizer import _stint_length_splits, candidate_strategies, find_optimal_strategy


def test_stint_length_splits_sum_to_total_laps():
    for n_stints in (1, 2, 3, 4):
        for lengths in _stint_length_splits(10, n_stints):
            assert sum(lengths) == 10
            assert len(lengths) == n_stints
            assert all(length >= 1 for length in lengths)


def test_stint_length_splits_count_matches_combinatorics():
    total_laps, n_stints = 10, 3
    splits = list(_stint_length_splits(total_laps, n_stints))
    assert len(splits) == comb(total_laps - 1, n_stints - 1)


def test_candidate_strategies_never_single_compound():
    for strategy in candidate_strategies(
        total_laps=6, compounds=["SOFT", "HARD"], max_stops=2
    ):
        assert len({stint.compound for stint in strategy}) >= 2


def test_candidate_strategies_only_uses_given_compounds():
    compounds = ["MEDIUM", "HARD"]
    for strategy in candidate_strategies(total_laps=6, compounds=compounds, max_stops=1):
        assert all(stint.compound in compounds for stint in strategy)


def test_candidate_strategies_excludes_compounds_with_no_curve():
    # Regression test: the optimizer used to search a hardcoded
    # SOFT/MEDIUM/HARD list regardless of what data was available, which
    # crashed simulate_strategy with KeyError for races (e.g. the 2026
    # Japanese GP) where a compound was never cleanly recorded.
    for strategy in candidate_strategies(
        total_laps=6, compounds=["MEDIUM", "HARD"], max_stops=3
    ):
        assert all(stint.compound != "SOFT" for stint in strategy)


def test_find_optimal_strategy_matches_hand_computed_minimum():
    # MEDIUM is only worth it for the first lap (90s < HARD's flat 91s);
    # every lap after that, HARD is faster or equal. The true minimum
    # total across all legal 1-stop splits of 5 laps is 464.0s - computed
    # by hand and cross-checked against every candidate split.
    curves = {
        "MEDIUM": DegradationCurve(intercept=90.0, slope=2.0),
        "HARD": DegradationCurve(intercept=91.0, slope=0.0),
    }
    _, best_time = find_optimal_strategy(
        total_laps=5, fuel_slope=0.0, curves=curves, pit_loss=10.0, max_stops=1
    )
    assert best_time == pytest.approx(464.0)


def test_find_optimal_strategy_raises_with_fewer_than_two_compounds():
    # candidate_strategies can never yield anything with <2 compounds
    # available (every legal strategy needs 2+), which used to silently
    # return (None, inf) instead of failing clearly.
    curves = {"HARD": DegradationCurve(intercept=90.0, slope=0.05)}
    with pytest.raises(ValueError):
        find_optimal_strategy(total_laps=10, fuel_slope=0.0, curves=curves, pit_loss=20.0)


def test_find_optimal_strategy_is_never_worse_than_any_single_candidate():
    curves = {
        "MEDIUM": DegradationCurve(intercept=88.0, slope=0.15),
        "HARD": DegradationCurve(intercept=90.0, slope=0.03),
    }
    from simulation import simulate_strategy

    total_laps, fuel_slope, pit_loss = 20, -0.02, 22.0
    _, best_time = find_optimal_strategy(
        total_laps, fuel_slope, curves, pit_loss, max_stops=2
    )
    for strategy in candidate_strategies(total_laps, list(curves.keys()), max_stops=2):
        assert best_time <= simulate_strategy(strategy, fuel_slope, curves, pit_loss) + 1e-9
