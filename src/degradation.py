"""Phase 1: fuel-load correction and tyre degradation model for a single race.

Builds a per-compound degradation curve (lap time vs tyre age) using only
laps that represent a clean "tyre wearing out" signal - pit in/out laps,
safety-car/VSC-affected laps, and internally inconsistent laps are excluded.
"""
from pathlib import Path
from typing import NamedTuple

import fastf1
import pandas as pd
from sklearn.linear_model import LinearRegression

CACHE_DIR = Path("data/fastf1_cache")

YEAR = 2026
ROUND_NUMBER = 1  # Australian Grand Prix


class DegradationCurve(NamedTuple):
    """A compound's fuel-corrected lap time as a straight line in tyre age.

    predicted_seconds = intercept + slope * tyre_age
    """
    intercept: float  # fuel-corrected lap time on a brand-new tyre (age 0)
    slope: float  # seconds lost per additional lap of tyre age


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

    IsAccurate does not check TyreLife specifically - some races (e.g. the
    2026 Barcelona GP, flagged in the Phase 0 report) have laps that pass
    the accuracy check but are still missing TyreLife, which breaks the
    regressions downstream. Those are dropped here too.
    """
    return session.laps.pick_accurate().dropna(subset=["TyreLife"])


def fit_fuel_effect(clean_laps: pd.DataFrame) -> float:
    """Estimate seconds gained per lap purely from the car getting lighter.

    Fits LapTime ~ LapNumber + TyreLife on the pooled, clean laps (all
    drivers, all compounds). TyreLife is included as a control variable:
    without it, the fuel trend and the tyre-degradation trend would be
    tangled together, since both grow together within a single stint. What
    separates them is that a pit stop resets TyreLife back to ~0 while
    LapNumber keeps climbing - across the whole field, drivers pit at
    different laps, so the two variables decorrelate enough for the
    regression to attribute each trend to the right cause.

    Returns the LapNumber coefficient (expected to be negative: each lap
    further into the race, lighter on fuel, tends to be a bit faster).
    """
    X = clean_laps[["LapNumber", "TyreLife"]].to_numpy(dtype=float)
    y = clean_laps["LapTime"].dt.total_seconds().to_numpy(dtype=float)
    model = LinearRegression().fit(X, y)
    fuel_slope, _tyre_slope = model.coef_
    return float(fuel_slope)


def apply_fuel_correction(laps: pd.DataFrame, fuel_slope: float) -> pd.Series:
    """Return lap times (seconds) with the fuel effect removed.

    Normalizes every lap to "what it would have taken at lap-1 fuel load",
    so that whatever trend remains as a function of tyre age is
    attributable to tyre degradation rather than fuel burn-off.
    """
    lap_seconds = laps["LapTime"].dt.total_seconds()
    return lap_seconds - fuel_slope * laps["LapNumber"]


def _remove_driver_pace_offset(df: pd.DataFrame, time_col: str) -> pd.Series:
    """Re-center each driver's lap times on the field's overall mean.

    Compound choice isn't random - e.g. in the Australian GP, SOFT was
    mostly run by backmarkers. Without this adjustment, a compound's fitted
    curve partly reflects "how fast are the cars that chose this compound"
    rather than the tyre itself. Subtracting each driver's own mean and
    adding back the grand mean keeps every driver centered at the same
    baseline, so only the within-driver effect of tyre age/compound remains.
    """
    grand_mean = df[time_col].mean()
    driver_mean = df.groupby("DriverNumber")[time_col].transform("mean")
    return df[time_col] - driver_mean + grand_mean


def fit_degradation_curves(
    clean_laps: pd.DataFrame, fuel_slope: float
) -> dict[str, DegradationCurve]:
    """Fit one straight-line degradation curve per tyre compound.

    Each compound gets its own regression (pace-adjusted lap time ~ tyre
    age) because compounds are race-specific and not physically comparable
    across each other, let alone across races (see project brief: SOFT at
    one race isn't the same physical tyre as SOFT at another).

    A tyre can never get faster with age - at best it doesn't wear at all.
    A negative fitted slope is therefore measurement noise (e.g. from a
    small sample), not a real effect, and is floored to 0. This matters a
    lot in practice: a strategy optimizer searching for the fastest total
    time will happily exploit a spuriously negative slope by recommending
    an unrealistically long stint on that compound, since the model would
    be telling it that tyre keeps improving forever.
    """
    corrected = apply_fuel_correction(clean_laps, fuel_slope)
    df = clean_laps.assign(FuelCorrectedLapTime=corrected)
    df["PaceAdjustedLapTime"] = _remove_driver_pace_offset(
        df, "FuelCorrectedLapTime"
    )

    curves = {}
    for compound, group in df.groupby("Compound"):
        X = group[["TyreLife"]].to_numpy(dtype=float)
        y = group["PaceAdjustedLapTime"].to_numpy(dtype=float)
        model = LinearRegression().fit(X, y)
        slope = max(float(model.coef_[0]), 0.0)
        curves[compound] = DegradationCurve(
            intercept=float(model.intercept_), slope=slope
        )
    return curves


if __name__ == "__main__":
    session = load_race_session()
    clean_laps = get_clean_laps(session)

    print(f"Total laps: {len(session.laps)}")
    print(f"Clean laps: {len(clean_laps)}")
    print(f"Drivers remaining: {clean_laps['Driver'].nunique()}")
    print(clean_laps.groupby("Compound").size())

    fuel_slope = fit_fuel_effect(clean_laps)
    print(f"\nFuel effect: {fuel_slope:.4f} sec/lap "
          f"(negative = cars get faster as fuel burns off)")
    corrected = apply_fuel_correction(clean_laps, fuel_slope)
    print(f"Mean raw lap time:       {clean_laps['LapTime'].dt.total_seconds().mean():.3f}s")
    print(f"Mean fuel-corrected time: {corrected.mean():.3f}s")

    print("\nDegradation curves (fuel-corrected seconds = intercept + slope * tyre_age):")
    curves = fit_degradation_curves(clean_laps, fuel_slope)
    for compound, curve in sorted(curves.items(), key=lambda kv: kv[1].intercept):
        n_laps = (clean_laps["Compound"] == compound).sum()
        print(
            f"  {compound:<8} intercept={curve.intercept:7.3f}s  "
            f"slope={curve.slope:+.4f} s/lap  (n={n_laps})"
        )
