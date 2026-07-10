"""Phase 4: Streamlit dashboard for actual vs. optimal strategy comparison.

Lets the user pick any of the season's completed races (all passed Phase 0
data validation - see reports/faz0_data_validation_report.md) and view the
actual-vs-optimal strategy comparison built live from that race's own data.
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from data_validation import RACES  # noqa: E402
from degradation import (  # noqa: E402
    fit_degradation_curves,
    fit_fuel_effect,
    get_clean_laps,
    load_race_session,
)
from optimizer import find_optimal_strategy  # noqa: E402
from report import extract_actual_strategy, plot_comparison  # noqa: E402
from simulation import estimate_pit_loss, simulate_strategy  # noqa: E402

st.set_page_config(page_title="F1 Strategy Simulator", layout="wide")
st.title("F1 Strategy Simulator")
st.caption(
    "Retrospective actual-vs-optimal pit strategy comparison, "
    "2026 season (backward-looking - not a live tool)."
)

race_labels = {
    f"{name}{' (sprint weekend)' if is_sprint else ''}": round_number
    for round_number, name, is_sprint in RACES
}
selected_label = st.sidebar.selectbox("Race", list(race_labels.keys()))
round_number = race_labels[selected_label]
race_name = selected_label.split(" (")[0]

st.sidebar.caption(
    "All races here passed Phase 0 data-quality validation - see "
    "[the report](../reports/faz0_data_validation_report.md) for per-race notes."
)


@st.cache_data(show_spinner="Loading race data and fitting model...")
def load_and_fit(round_number: int):
    session = load_race_session(round_number)
    clean_laps = get_clean_laps(session)
    fuel_slope = fit_fuel_effect(clean_laps)
    curves = fit_degradation_curves(clean_laps, fuel_slope)
    pit_loss = estimate_pit_loss(session)
    total_laps = session.total_laps
    winner = session.results.iloc[0]["Abbreviation"]

    # A driver can only be shown if every compound in their actual race is
    # one we fit a curve for. Some compounds (e.g. SOFT in the 2026
    # Japanese GP) are used so rarely or so unreliably that every lap on
    # them gets filtered out of the "clean" set - no curve gets fit, and
    # simulate_strategy would crash trying to price a lap on it.
    all_drivers = sorted(session.laps["Driver"].unique().tolist())
    available_compounds = set(curves.keys())
    drivers = [
        d
        for d in all_drivers
        if set(
            session.laps.loc[session.laps["Driver"] == d, "Compound"].dropna()
        )
        <= available_compounds
    ]
    excluded_drivers = sorted(set(all_drivers) - set(drivers))

    return {
        "fuel_slope": fuel_slope,
        "curves": curves,
        "pit_loss": pit_loss,
        "total_laps": total_laps,
        "drivers": drivers,
        "excluded_drivers": excluded_drivers,
        "winner": winner,
    }


@st.cache_data(show_spinner="Searching for the optimal strategy...")
def optimal_for(round_number: int, total_laps: int, fuel_slope: float, curves: dict, pit_loss: float):
    return find_optimal_strategy(total_laps, fuel_slope, curves, pit_loss)


@st.cache_data(show_spinner=False)
def actual_for(round_number: int, driver: str, fuel_slope: float, curves: dict, pit_loss: float):
    # round_number is only part of the cache key here - the actual laps
    # come from re-loading the session, which is itself FastF1-cached to
    # disk, so this stays fast.
    session = load_race_session(round_number)
    strategy = extract_actual_strategy(session, driver)
    total = simulate_strategy(strategy, fuel_slope, curves, pit_loss)
    return strategy, total


model = load_and_fit(round_number)

default_index = (
    model["drivers"].index(model["winner"])
    if model["winner"] in model["drivers"]
    else 0
)
driver = st.sidebar.selectbox(
    "Driver (actual strategy shown)", model["drivers"], index=default_index
)
if model["excluded_drivers"]:
    st.sidebar.caption(
        "Not listed (used a tyre compound too rarely in this race for us "
        "to model it): " + ", ".join(model["excluded_drivers"])
    )

actual_strategy, actual_time = actual_for(
    round_number, driver, model["fuel_slope"], model["curves"], model["pit_loss"]
)
optimal_strategy, optimal_time = optimal_for(
    round_number, model["total_laps"], model["fuel_slope"], model["curves"], model["pit_loss"]
)

col1, col2, col3 = st.columns(3)
col1.metric("Actual (predicted)", f"{actual_time / 60:.2f} min")
col2.metric("Optimal (predicted)", f"{optimal_time / 60:.2f} min")
col3.metric("Delta", f"{actual_time - optimal_time:+.1f} s")

fig = plot_comparison(
    actual_strategy, actual_time, optimal_strategy, optimal_time, driver, race_name
)
st.pyplot(fig)

with st.expander("Known limitations"):
    st.markdown(
        "- Green-flag pace only - safety car/VSC periods are not "
        "accounted for in this optimizer search (see Phase 3 for a "
        "dedicated example on the British GP).\n"
        "- Overtaking difficulty is not modeled - at circuits like Monaco "
        "the optimal strategy shown here may not have been achievable in "
        "traffic.\n"
        "- A single track-average pit loss is used for every stop."
    )
