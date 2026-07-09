"""Phase 2: dirty-air / traffic classification.

Classifies laps as "clean air" or "in traffic" using FastF1's per-lap
DistanceToDriverAhead telemetry channel, converted to a time gap using the
car's own speed at each sample.
"""
import time
from pathlib import Path

import pandas as pd

from degradation import YEAR, get_clean_laps, load_race_session

TRAFFIC_GAP_THRESHOLD_S = 1.5  # a gap under this is considered "dirty air"
CACHE_DIR = Path("data/traffic_cache")


def min_time_gap_to_driver_ahead(lap) -> float:
    """Return the smallest time gap (seconds) to the car ahead during a lap.

    Uses FastF1's DistanceToDriverAhead (meters) divided by the car's own
    speed at each sample to get a time-based gap - more physically
    meaningful than a fixed distance threshold, since a 60m gap in a slow
    corner is a very different situation than 60m on a straight.

    Must be called per lap, not on a bulk multi-lap selection: FastF1's own
    docs warn that computing this telemetry channel over long time spans
    accumulates integration error.

    Returns +inf if no car-ahead data is available for this lap (e.g. the
    race leader, who has no one to draft off of).
    """
    tel = lap.get_telemetry()
    if tel.empty or "DistanceToDriverAhead" not in tel.columns:
        return float("inf")

    speed_mps = tel["Speed"] / 3.6
    valid = (speed_mps > 0) & tel["DistanceToDriverAhead"].notna()
    if not valid.any():
        return float("inf")

    time_gap = tel.loc[valid, "DistanceToDriverAhead"] / speed_mps[valid]
    return float(time_gap.min())


def is_clean_air(lap, threshold_s: float = TRAFFIC_GAP_THRESHOLD_S) -> bool:
    return min_time_gap_to_driver_ahead(lap) >= threshold_s


def classify_laps(
    clean_laps: pd.DataFrame, round_number: int
) -> pd.DataFrame:
    """Classify every lap in clean_laps as clean-air or traffic.

    Each lap costs ~0.4s (a per-lap telemetry computation - see
    min_time_gap_to_driver_ahead), so results are cached to disk per race
    and reused on subsequent runs instead of being recomputed.

    Returns a DataFrame indexed the same as clean_laps, with two added
    columns: MinGapSeconds and IsCleanAir.
    """
    cache_path = CACHE_DIR / f"{YEAR}_round{round_number}.csv"
    if cache_path.exists():
        cached = pd.read_csv(cache_path, index_col=0)
        return clean_laps.join(cached)

    gaps = [min_time_gap_to_driver_ahead(lap) for _, lap in clean_laps.iterrows()]
    result = pd.DataFrame(
        {
            "MinGapSeconds": gaps,
            "IsCleanAir": [g >= TRAFFIC_GAP_THRESHOLD_S for g in gaps],
        },
        index=clean_laps.index,
    )

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    result.to_csv(cache_path)
    return clean_laps.join(result)


if __name__ == "__main__":
    from degradation import ROUND_NUMBER

    session = load_race_session()
    clean_laps = get_clean_laps(session)

    print(f"Classifying {len(clean_laps)} laps (cached after first run)...")
    t0 = time.time()
    classified = classify_laps(clean_laps, ROUND_NUMBER)
    elapsed = time.time() - t0

    n_clean = classified["IsCleanAir"].sum()
    n_traffic = (~classified["IsCleanAir"]).sum()
    print(f"Done in {elapsed:.1f}s")
    print(f"Clean air: {n_clean} laps ({n_clean / len(classified):.1%})")
    print(f"Traffic:   {n_traffic} laps ({n_traffic / len(classified):.1%})")
