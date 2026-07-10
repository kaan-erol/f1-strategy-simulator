"""Phase 1: strategy search / optimizer.

Scans every realistic pit strategy (1 to 3 stops) and returns the one
predicted to give the fastest total race time, using the simulation
engine from simulation.py.
"""
import time
from itertools import combinations, product

from degradation import fit_degradation_curves, fit_fuel_effect, get_clean_laps, load_race_session
from simulation import Stint, Strategy, estimate_pit_loss, simulate_strategy

MAX_STOPS = 3


def _stint_length_splits(total_laps: int, n_stints: int):
    """Every way to split total_laps into n_stints positive-length stints."""
    if n_stints == 1:
        yield (total_laps,)
        return
    for cuts in combinations(range(1, total_laps), n_stints - 1):
        bounds = (0,) + cuts + (total_laps,)
        yield tuple(bounds[i + 1] - bounds[i] for i in range(n_stints))


def candidate_strategies(
    total_laps: int, compounds: list[str], max_stops: int = MAX_STOPS
):
    """Yield every strategy with 1 to max_stops stops that uses 2+ compounds.

    Real F1 sporting regulations require at least two different dry
    compounds in a dry race - a single-compound strategy is not legal, so
    it's excluded from the search rather than left for the optimizer to
    (correctly, but uselessly) reject on its own.

    `compounds` should be restricted to compounds a degradation curve was
    actually fit for (some races never see one of the three - e.g. no SOFT
    was run at all in the 2026 Japanese GP); otherwise the search proposes
    strategies simulate_strategy can't price, since there's no curve to
    predict lap times from.
    """
    for n_stops in range(1, max_stops + 1):
        n_stints = n_stops + 1
        for lengths in _stint_length_splits(total_laps, n_stints):
            for combo in product(compounds, repeat=n_stints):
                if len(set(combo)) < 2:
                    continue
                yield [Stint(c, laps) for c, laps in zip(combo, lengths)]


def find_optimal_strategy(
    total_laps: int,
    fuel_slope: float,
    curves: dict,
    pit_loss: float,
    max_stops: int = MAX_STOPS,
) -> tuple[Strategy, float]:
    """Brute-force search: return the (strategy, total_seconds) with the lowest time."""
    available_compounds = list(curves.keys())
    best_strategy: Strategy | None = None
    best_time = float("inf")
    for strategy in candidate_strategies(total_laps, available_compounds, max_stops):
        total = simulate_strategy(strategy, fuel_slope, curves, pit_loss)
        if total < best_time:
            best_time = total
            best_strategy = strategy

    if best_strategy is None:
        raise ValueError(
            f"No legal strategy exists with the available compounds "
            f"{available_compounds} - at least 2 are required (real F1 "
            f"rules require 2+ dry compounds per race)."
        )
    return best_strategy, best_time


if __name__ == "__main__":
    session = load_race_session()
    clean_laps = get_clean_laps(session)
    fuel_slope = fit_fuel_effect(clean_laps)
    curves = fit_degradation_curves(clean_laps, fuel_slope)
    pit_loss = estimate_pit_loss(session)
    total_laps = session.total_laps

    t0 = time.time()
    best_strategy, best_time = find_optimal_strategy(
        total_laps, fuel_slope, curves, pit_loss
    )
    elapsed = time.time() - t0

    print(f"Searched {MAX_STOPS}-stop strategy space in {elapsed:.1f}s")
    print(f"\nOptimal strategy: {best_strategy}")
    print(f"Predicted total race time: {best_time:.1f}s ({best_time / 60:.2f} min)")
