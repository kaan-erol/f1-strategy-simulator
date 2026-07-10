from data_validation import (
    RaceReport,
    _ACCURACY_FAIL_RE,
    _EARLY_FINISH_RE,
    _POSITION_INCOMPLETE_RE,
    _TYRE_STINT_FIX_RE,
)


def test_status_is_clean_with_no_issues():
    report = RaceReport(round_number=1, name="Test GP", is_sprint_weekend=False)
    assert report.status == "CLEAN"


def test_status_is_attention_when_issues_present():
    report = RaceReport(round_number=1, name="Test GP", is_sprint_weekend=False)
    report.issues.append("something's off")
    assert report.status == "ATTENTION"


def test_status_is_unusable_when_load_failed():
    report = RaceReport(
        round_number=1, name="Test GP", is_sprint_weekend=False, load_ok=False
    )
    assert report.status == "UNUSABLE"


def test_notes_alone_do_not_downgrade_status():
    # Notes are for benign, informational warnings - only real issues
    # should move a race out of CLEAN.
    report = RaceReport(round_number=1, name="Test GP", is_sprint_weekend=False)
    report.notes.append("harmless FastF1 log line")
    assert report.status == "CLEAN"


def test_position_incomplete_regex_extracts_driver_number():
    m = _POSITION_INCOMPLETE_RE.match("Driver 241: Position data is incomplete!")
    assert m.group(1) == "241"


def test_accuracy_fail_regex_extracts_driver_number():
    m = _ACCURACY_FAIL_RE.match(
        "Failed to perform lap accuracy check - all laps marked as inaccurate (driver 81)"
    )
    assert m.group(1) == "81"


def test_early_finish_regex_matches_known_message_shape():
    assert _EARLY_FINISH_RE.match(
        "Driver 12 completed the race distance 00:00.022000 before the "
        "recorded end of the session."
    )


def test_tyre_stint_fix_regex_matches_known_message_shape():
    assert _TYRE_STINT_FIX_RE.match(
        "Fixed incorrect tyre stint information for driver '87'"
    )
