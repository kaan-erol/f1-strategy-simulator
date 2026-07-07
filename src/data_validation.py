"""Phase 0: FastF1 data quality validation for the completed 2026 season races.

For each race, checks whether lap times, tire compound/age, pit laps, and
TrackStatus data are complete and usable, then writes a report to
reports/faz0_data_validation_report.md.
"""
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import fastf1

CACHE_DIR = Path("data/fastf1_cache")
REPORT_PATH = Path("reports/faz0_data_validation_report.md")

# Known benign FastF1 log patterns: these don't affect actual data quality,
# so they don't downgrade a race's status - they're kept as informational notes only.
_POSITION_INCOMPLETE_RE = re.compile(r"^Driver (\d+): Position data is incomplete!$")
_EARLY_FINISH_RE = re.compile(
    r"^Driver \d+ completed the race distance .+ before the recorded end "
    r"of the session\.$"
)
_TYRE_STINT_FIX_RE = re.compile(
    r"^Fixed incorrect tyre stint information for driver '\d+'$"
)
_ACCURACY_FAIL_RE = re.compile(
    r"^Failed to perform lap accuracy check - all laps marked as inaccurate "
    r"\(driver (\d+)\)$"
)

# (round number, race name, is sprint weekend) - verified with fastf1.get_event_schedule(2026)
RACES = [
    (1, "Australian Grand Prix", False),
    (2, "Chinese Grand Prix", True),
    (3, "Japanese Grand Prix", False),
    (4, "Miami Grand Prix", True),
    (5, "Canadian Grand Prix", True),
    (6, "Monaco Grand Prix", False),
    (7, "Barcelona Grand Prix", False),
    (8, "Austrian Grand Prix", False),
    (9, "British Grand Prix", True),
]


class _WarningCapture(logging.Handler):
    """Collects WARNING+ level messages from FastF1's own logger.

    Used to catch issues (e.g. known 2026 season bugs, lap-accuracy check
    failures) that occur during session.load().
    """

    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.setFormatter(logging.Formatter("{message}", style="{"))
        self.records: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(self.format(record))


@dataclass
class RaceReport:
    round_number: int
    name: str
    is_sprint_weekend: bool
    load_ok: bool = True
    issues: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    @property
    def status(self) -> str:
        if not self.load_ok:
            return "UNUSABLE"
        if self.issues:
            return "ATTENTION"
        return "CLEAN"


def validate_race(round_number: int, name: str, is_sprint: bool) -> RaceReport:
    report = RaceReport(round_number, name, is_sprint)

    capture = _WarningCapture()
    fastf1_logger = logging.getLogger("fastf1")
    fastf1_logger.addHandler(capture)
    try:
        session = fastf1.get_session(2026, round_number, "R")
        session.load()
    except Exception as exc:
        report.load_ok = False
        report.issues.append(f"Session failed to load: {exc!r}")
        return report
    finally:
        fastf1_logger.removeHandler(capture)

    laps = session.laps
    n_drivers = laps["Driver"].nunique()
    n_laps = len(laps)
    missing_laptime = int(laps["LapTime"].isna().sum())
    missing_compound = int(laps["Compound"].isna().sum())
    missing_tyrelife = int(laps["TyreLife"].isna().sum())
    pit_stops = int(laps["PitInTime"].notna().sum())
    track_status_codes = (
        sorted(session.track_status["Status"].unique().tolist())
        if not session.track_status.empty
        else []
    )

    real_drivers = set(session.drivers)
    accuracy_warnings = [r for r in capture.records if "accuracy check" in r]
    remaining = [r for r in capture.records if "accuracy check" not in r]

    other_warnings = []
    for w in remaining:
        pos_match = _POSITION_INCOMPLETE_RE.match(w)
        if pos_match:
            if pos_match.group(1) not in real_drivers:
                # Not a real driver identity (e.g. safety/course car) - informational
                # only, does not affect data quality.
                report.notes.append(
                    f"{w} (not in the real driver list, likely safety/course car "
                    "data - can be ignored)"
                )
            else:
                other_warnings.append(w)
        elif _EARLY_FINISH_RE.match(w):
            report.notes.append(f"{w} (harmless timing discrepancy, doesn't affect lap data)")
        elif _TYRE_STINT_FIX_RE.match(w):
            report.notes.append(f"{w} (auto-corrected by FastF1)")
        else:
            other_warnings.append(w)

    report.stats = {
        "drivers": n_drivers,
        "total_laps": n_laps,
        "missing_laptime": missing_laptime,
        "missing_compound": missing_compound,
        "missing_tyrelife": missing_tyrelife,
        "pit_stops": pit_stops,
        "track_status_codes": track_status_codes,
        "accuracy_warning_count": len(accuracy_warnings),
    }

    if n_drivers < 15:
        report.issues.append(f"Too few drivers loaded: {n_drivers}")
    if n_laps == 0:
        report.load_ok = False
        report.issues.append("No lap data at all")
    if missing_laptime > n_laps * 0.05:
        report.issues.append(
            f"High LapTime missingness: {missing_laptime}/{n_laps} laps"
        )
    if missing_compound > 0:
        report.issues.append(f"{missing_compound} laps missing Compound data")
    if missing_tyrelife > 0:
        report.issues.append(f"{missing_tyrelife} laps missing TyreLife data")
    if not track_status_codes:
        report.issues.append("TrackStatus data is empty")
    if accuracy_warnings:
        failed_drivers = [
            m.group(1)
            for w in accuracy_warnings
            if (m := _ACCURACY_FAIL_RE.match(w))
        ]
        who = ", ".join(failed_drivers) if failed_drivers else "?"
        report.issues.append(
            f"{len(accuracy_warnings)} driver(s) (number: {who}) failed the "
            "lap-accuracy check - all their laps are marked 'inaccurate' and "
            "should be excluded from the degradation regression (other drivers unaffected)"
        )
    for w in other_warnings:
        report.issues.append(f"FastF1 warning: {w}")

    return report


def render_markdown(reports: list[RaceReport]) -> str:
    lines = [
        "# Phase 0 - Data Validation Report",
        "",
        "FastF1 data quality check for the 2026 season's 9 completed races.",
        "",
        "| # | Race | Sprint? | Status | Drivers | Laps | Pit stops | TrackStatus codes |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in reports:
        sprint = "Yes" if r.is_sprint_weekend else "No"
        codes = ", ".join(r.stats.get("track_status_codes", [])) or "-"
        lines.append(
            f"| {r.round_number} | {r.name} | {sprint} | {r.status} | "
            f"{r.stats.get('drivers', '-')} | {r.stats.get('total_laps', '-')} | "
            f"{r.stats.get('pit_stops', '-')} | {codes} |"
        )

    lines.append("")
    lines.append("## Details")
    for r in reports:
        lines.append(f"\n### {r.round_number}. {r.name} - {r.status}")
        if not r.issues:
            lines.append("No issues found.")
        else:
            for issue in r.issues:
                lines.append(f"- {issue}")
        for note in r.notes:
            lines.append(f"- (note) {note}")

    lines.append("\n## Summary")
    clean = [r for r in reports if r.status == "CLEAN"]
    attention = [r for r in reports if r.status == "ATTENTION"]
    unusable = [r for r in reports if r.status == "UNUSABLE"]
    lines.append(f"- Clean: {len(clean)} races - {', '.join(r.name for r in clean) or '-'}")
    lines.append(
        f"- Needs attention: {len(attention)} races - "
        f"{', '.join(r.name for r in attention) or '-'}"
    )
    lines.append(
        f"- Unusable: {len(unusable)} races - "
        f"{', '.join(r.name for r in unusable) or '-'}"
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(str(CACHE_DIR))

    reports = [validate_race(rnd, name, sprint) for rnd, name, sprint in RACES]

    markdown = render_markdown(reports)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(markdown, encoding="utf-8")
    print(markdown)
    print(f"Report written: {REPORT_PATH}")


if __name__ == "__main__":
    main()
