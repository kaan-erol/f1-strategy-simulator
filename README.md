# F1 Strategy Simulator

A retrospective analysis tool for the 2026 Formula 1 season. For a given
completed race, it builds a tyre-degradation model from that race's own lap
data, simulates candidate pit strategies, and compares the strategy a driver
actually raced against the model's optimal strategy.

**This is not a live tool.** [FastF1](https://github.com/theOehrly/Fast-F1)
only exposes session data after a race has finished, so there is no
real-time element - it's a backward-looking simulation, not a race-day
prediction engine.

## Example output

![Actual vs. optimal strategy, Australian GP](reports/phase1_australia_strategy_comparison.png)

For the 2026 Australian GP, the model estimates the race winner's actual
strategy (12 laps MEDIUM → 46 laps HARD) was about **10 seconds slower**
than the model-optimal split (37 laps MEDIUM → 21 laps HARD), assuming
green-flag pace throughout.

![Effect of dirty-air filtering on degradation curves, three races](reports/phase2_traffic_filter_comparison.png)

Filtering out traffic-affected laps before fitting the degradation curve
makes a clear difference in Australia and Austria (filtered curves run
faster and MEDIUM's slope stops being an artifact - see below). Japan is
more ambiguous: only 22% of its laps were clean air, and the filtered and
unfiltered curves actually cross for MEDIUM and HARD. See
[Known limitations](#known-limitations).

![Naive vs. safety-car-corrected simulation, British GP](reports/phase3_britain_safety_car.png)

The degradation model has no notion of a safety car: for the British GP
(safety car deployed lap 48 after a spin), naively applying it to a
non-pitting driver's actual race is off by -284.5s. Substituting real lap
times for caution and pit in/out laps - rather than asking a green-flag
model to predict them - cuts that to -51.2s, and that remainder is fully
explained by ordinary per-lap model noise on the unaffected laps, not by
any remaining safety-car effect.

## How it works

The pipeline runs in stages, each in its own module under `src/`:

1. **`data_validation.py`** (Phase 0) - checks FastF1 data quality (lap
   times, tyre compound/age, pit laps, track status) across all completed
   races of the season before any modeling starts. Output:
   [`reports/faz0_data_validation_report.md`](reports/faz0_data_validation_report.md).
2. **`degradation.py`** (Phase 1) - for one race:
   - Uses FastF1's own `IsAccurate` flag to drop pit in/out laps,
     safety-car/VSC-affected laps, and laps with inconsistent timing.
   - Fits a fuel-effect slope (seconds gained per lap as fuel burns off) by
     regressing lap time on lap number *and* tyre age together - pit stops
     reset tyre age but not lap number, which is what lets the regression
     tell the two effects apart.
   - Fits a per-compound degradation curve (lap time vs. tyre age), with
     each driver's own pace re-centered out first so the curve reflects the
     tyre, not which cars happened to run that compound. A curve is never
     allowed a negative slope (a tyre cannot get faster with age; a fitted
     negative slope is measurement noise, not a real effect).
3. **`simulation.py`** (Phase 1) - converts a candidate strategy (an
   ordered list of compound + stint-length pairs) into a predicted total
   race time, using the fuel/degradation model plus a pit-loss estimate
   (derived only from stops made entirely under green flag, since
   caution-period stops aren't representative of a normal strategic cost).
4. **`optimizer.py`** (Phase 1) - brute-forces every realistic 1-to-3-stop
   strategy (rejecting single-compound strategies, since real F1 rules
   require at least two dry compounds) and returns the fastest.
5. **`report.py`** (Phase 1) - reconstructs a driver's actual strategy from
   the race data, simulates it, and plots it against the optimizer's result.
6. **`traffic_filter.py`** (Phase 2) - classifies each lap as clean-air or
   in-traffic using FastF1's `DistanceToDriverAhead` telemetry, converted to
   a time gap via the car's own speed. Must run per lap rather than in bulk
   (FastF1's telemetry accumulates integration error over long time spans),
   so results are cached to `data/traffic_cache/` (committed - small, but
   ~0.4s/lap to (re)compute).
7. **`traffic_report.py`** (Phase 2) - fits degradation curves both with and
   without the traffic filter, for multiple races, and plots them side by
   side.
8. **`safety_car.py`** (Phase 3) - for a race with a real safety car (the
   British GP), compares a driver's actual total race time against two
   model predictions: naive (blind to caution/pit laps, exactly what
   Phases 1-2 would produce) and corrected (real lap times substituted in
   for laps the degradation model has no way to predict).
9. **`dashboard/app.py`** (Phase 4) - a Streamlit UI over the Phase 1
   pipeline: pick any of the 9 Phase-0-validated races and a driver, and
   it runs the degradation fit, optimizer search, and comparison chart
   live for that selection (session load and the optimizer search are
   cached per race, so revisiting a race is instant).

## Getting started

```bash
python -m venv .venv
source .venv/Scripts/activate  # Windows Git Bash; use .venv/bin/activate on macOS/Linux
pip install -r requirements.txt

python src/data_validation.py   # Phase 0: data quality report for all races
python src/report.py            # Phase 1: actual vs. optimal comparison for Australia
python src/traffic_report.py    # Phase 2: filtered vs. unfiltered curves, 3 races
python src/safety_car.py        # Phase 3: naive vs. corrected simulation, British GP
streamlit run dashboard/app.py  # Phase 4: interactive dashboard, all 9 races

pytest                          # run the test suite (~3s, no network needed)
```

The test suite (`tests/`) covers the pure regression/simulation/optimizer
logic with synthetic data - it doesn't hit FastF1 or the network, so it's
fast but doesn't replace running the scripts above against a real race.

FastF1 caches downloaded session data under `data/fastf1_cache/` (gitignored)
so repeated runs don't re-fetch from the network. The dashboard's optimizer
search takes roughly 30-90 seconds per race the first time it's viewed
(longer races search a bigger space); switching back to an already-viewed
race is instant.

## Known limitations

- **No live/real-time element** - inherent to how FastF1 sources its data.
- **Overtaking difficulty is not modeled.** At street circuits like Monaco,
  the real strategy is dominated by track position, not tyre degradation -
  the model's "optimal" strategy would not necessarily have been achievable
  in traffic.
- **No team-specific pit crew performance.** A single track-average pit
  loss is used for every stop.
- **No dynamic weather modeling** (dry vs. wet).
- **Safety car strategy timing is not modeled going forward.** Phase 3
  explains a safety car's effect on a race that already happened (by
  substituting real lap times for caution/pit laps); it does not simulate
  *when* a hypothetical safety car might be deployed or how a strategist
  should react to one in real time - that would require modeling the SC's
  own (essentially random) timing, which is out of scope.
- **The traffic filter's classification isn't fully independent of tyre
  age.** In Japan, only 22% of laps were clean air (vs. 51% in Australia
  and 41% in Austria), and the filtered degradation curves for MEDIUM and
  HARD actually cross the unfiltered ones instead of uniformly improving
  them. A likely explanation: at a tight, low-overtaking circuit like
  Suzuka, "clean air" may disproportionately coincide with a driver having
  already fallen back due to worn tyres, rather than with genuinely open
  track - which would bias which tyre ages get sampled in the filtered set.
  Not resolved; noted as an open question rather than smoothed over.

## Data source

Built on [FastF1](https://github.com/theOehrly/Fast-F1), which sources
Formula 1's public timing data. All race data belongs to F1/FIA; this is
an independent analysis, not an official or commercial product.

## Project status

- **Phase 0** (data validation): done, all 9 completed 2026 races checked.
- **Phase 1** (MVP: fuel correction, degradation model, simulation,
  optimizer, actual-vs-optimal comparison): done for the Australian GP.
- **Phase 2** (dirty-air filtering, expand to more races): done for
  Australia, Japan, and Austria.
- **Phase 3** (safety car / VSC effects): done for the British GP.
- **Phase 4** (Streamlit dashboard covering all validated races): done -
  all 9 races and any driver are selectable.

All phases from the original project plan are complete. See
[Known limitations](#known-limitations) for what's deliberately out of
scope rather than left unfinished.

## Tech stack

Python 3.12, [FastF1](https://github.com/theOehrly/Fast-F1), pandas, numpy,
scikit-learn, matplotlib, Streamlit (Phase 4), pytest.

## License

Code is [MIT licensed](LICENSE). See [Data source](#data-source) above for
the terms on the underlying F1 timing data.
