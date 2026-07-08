"""Phase 1: fuel-load correction and tyre degradation model for a single race.

Builds a per-compound degradation curve (lap time vs tyre age) using only
laps that represent a clean "tyre wearing out" signal - pit in/out laps,
safety-car/VSC-affected laps, and internally inconsistent laps are excluded.
"""
from pathlib import Path

import fastf1
import pandas as pd

CACHE_DIR = Path("data/fastf1_cache")

YEAR = 2026
ROUND_NUMBER = 1  # Australian Grand Prix


def load_race_session(round_number: int = ROUND_NUMBER):
    """Load a Race session, with FastF1 caching enabled."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(str(CACHE_DIR))
    session = fastf1.get_session(YEAR, round_number, "R")
    session.load()
    return session


def get_clean_laps(session) -> pd.DataFrame:
    """Return laps suitable for fitting the degradation/fuel model.

    Uses FastF1's own `IsAccurate` flag, which already excludes pit in/out
    laps, laps under safety car/VSC/red flag, the lap right after a safety
    car restart, and laps with internally inconsistent sector/lap times.
    Drivers whose entire accuracy check failed (e.g. due to missing timing
    data) are dropped automatically, since all of their laps end up flagged
    inaccurate.
    """
    return session.laps.pick_accurate()


if __name__ == "__main__":
    session = load_race_session()
    clean_laps = get_clean_laps(session)

    print(f"Total laps: {len(session.laps)}")
    print(f"Clean laps: {len(clean_laps)}")
    print(f"Drivers remaining: {clean_laps['Driver'].nunique()}")
    print(clean_laps.groupby("Compound").size())
