"""Tests for biz award monitor. Run: python3 -m pytest tests/test_biz_monitor.py -v"""

import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from unittest.mock import patch, MagicMock, ANY

import monitor_biz_london as mbl

import pytest


@pytest.fixture(autouse=True)
def never_touch_the_real_crontab(monkeypatch):
    """2026-12-06: main() calls schedule_next(), which installs or removes a real
    crontab line. Running the suite therefore edited the user's crontab, twice
    adding a line that ran pytest every 8 hours. The tests must never reach it."""
    calls = []
    monkeypatch.setattr(mbl, "install_cron", lambda: calls.append("install"))
    monkeypatch.setattr(mbl, "remove_cron", lambda: calls.append("remove"))
    return calls


SAMPLE_AWARD = {
    "Date": "2026-09-04",
    "Route": {"OriginAirport": "SFO", "DestinationAirport": "LHR"},
    "Source": "united",
    "JAvailable": True,
    "JMileageCost": "70000",
    "JRemainingSeats": 4,
    "JTotalTaxes": 600,
    "JAirlines": "UA",
    "JDirect": True,
    "ComputedLastSeen": None,
}

SAMPLE_AWARD_HIGH_MILES = dict(SAMPLE_AWARD, JMileageCost="90000", Source="flyingblue")
SAMPLE_AWARD_LOW_SEATS = dict(SAMPLE_AWARD, JRemainingSeats=1, Source="virginatlantic")
SAMPLE_AWARD_NO_J = dict(SAMPLE_AWARD, JAvailable=False)


def test_filter_favorable_keeps_good_award():
    result = mbl.filter_favorable([SAMPLE_AWARD])
    assert len(result) == 1
    assert result[0] == SAMPLE_AWARD


def test_filter_favorable_removes_high_miles():
    result = mbl.filter_favorable([SAMPLE_AWARD, SAMPLE_AWARD_HIGH_MILES])
    assert len(result) == 1
    assert result[0]["Source"] == "united"


def test_filter_favorable_removes_low_seats():
    result = mbl.filter_favorable([SAMPLE_AWARD, SAMPLE_AWARD_LOW_SEATS])
    assert len(result) == 1
    assert result[0]["Source"] == "united"


def test_filter_favorable_removes_no_j():
    result = mbl.filter_favorable([SAMPLE_AWARD, SAMPLE_AWARD_NO_J])
    assert len(result) == 1


def test_read_state_missing_file():
    state = mbl.read_state("/nonexistent/state.json")
    assert state["run_number"] == 0
    assert state["seen_ids"] == []


def test_read_state_existing_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({"run_number": 3, "seen_ids": ["abc"], "last_run_at": "2026-07-22T00:00"}, f)
        fname = f.name
    state = mbl.read_state(fname)
    assert state["run_number"] == 3
    assert "abc" in state["seen_ids"]
    os.unlink(fname)


def test_write_state():
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as f:
        fname = f.name
    state = {"run_number": 1, "seen_ids": [], "last_run_at": ""}
    mbl.write_state(state, fname)
    with open(fname) as f:
        loaded = json.load(f)
    assert loaded["run_number"] == 1
    os.unlink(fname)


def test_check_state_returns_true_for_new():
    state = {"seen_ids": []}
    award_id = mbl.award_id(SAMPLE_AWARD)
    assert mbl.check_state(award_id, state) is True


def test_check_state_returns_false_for_seen():
    aid = mbl.award_id(SAMPLE_AWARD)
    state = {"seen_ids": [aid]}
    assert mbl.check_state(aid, state) is False


def test_update_state_appends_seen_id():
    state = {"seen_ids": []}
    mbl.update_state(SAMPLE_AWARD, state, "state.json")
    assert len(state["seen_ids"]) == 1
    assert mbl.award_id(SAMPLE_AWARD) in state["seen_ids"]


def test_award_id_is_deterministic():
    id1 = mbl.award_id(SAMPLE_AWARD)
    id2 = mbl.award_id(dict(SAMPLE_AWARD))
    assert id1 == id2


def test_award_id_changes_with_date():
    a1 = dict(SAMPLE_AWARD, Date="2026-09-04")
    a2 = dict(SAMPLE_AWARD, Date="2026-09-05")
    assert mbl.award_id(a1) != mbl.award_id(a2)


@patch("monitor_biz_london.send_email")
@patch("monitor_biz_london.query_seats_aero")
def test_main_finds_and_alerts(mock_query, mock_send, tmp_path):
    mock_query.return_value = {"data": [SAMPLE_AWARD]}
    state_file = str(tmp_path / "state.json")
    log_file = str(tmp_path / "run.log")

    mbl.main(run_number=1, total_runs=3, state_path=state_file, log_path=log_file, api_key="test", email_cfg={"email": "x@x", "password": "p"})

    mock_send.assert_called_once()
    state = json.load(open(state_file))
    assert len(state["seen_ids"]) == 1


@patch("monitor_biz_london.query_seats_aero")
def test_main_skips_duplicate(mock_query, tmp_path):
    mock_query.return_value = {"data": [SAMPLE_AWARD]}
    state_file = str(tmp_path / "state.json")
    log_file = str(tmp_path / "run.log")
    seen_id = mbl.award_id(SAMPLE_AWARD)
    mbl.write_state({"run_number": 0, "seen_ids": [seen_id], "last_run_at": ""}, state_file)

    with patch("monitor_biz_london.send_email") as mock_send:
        mbl.main(run_number=2, total_runs=3, state_path=state_file, log_path=log_file, api_key="test", email_cfg={"email": "x@x", "password": "p"})
        mock_send.assert_not_called()


@patch("monitor_biz_london.query_seats_aero")
def test_main_api_error_continues(mock_query, tmp_path):
    mock_query.side_effect = Exception("API down")
    state_file = str(tmp_path / "state.json")
    log_file = str(tmp_path / "run.log")
    mbl.main(run_number=1, total_runs=3, state_path=state_file, log_path=log_file, api_key="test", email_cfg={"email": "x@x", "password": "p"})
    state = json.load(open(state_file))
    assert state["run_number"] == 1


def test_build_url_contains_sources():
    url = mbl.build_url("flyingblue", "key123")
    assert "flyingblue" in url
    assert "SFO,OAK,SJC" in url
    assert "LHR,LGW" in url
    assert "2026-09-02" in url
    assert "2026-09-08" in url
    assert "business" in url
    assert "include_filtered=true" in url


def test_email_subject_format():
    award = SAMPLE_AWARD
    subject = mbl.email_subject(award)
    assert "Biz" in subject
    assert "SFO" in subject
    assert "LHR" in subject
    assert "70000" in subject
    assert "6" in subject


def test_missing_api_key_is_a_failure_not_a_silent_success(tmp_path, monkeypatch):
    """The cron line sourced .env without exporting it, so the key never reached
    Python and every run exited 0 having done nothing. A job that cannot run at
    all must exit non-zero so cron-run.sh records and alerts it."""
    monkeypatch.delenv("SEATS_AERO_API_KEY", raising=False)
    state_file = str(tmp_path / "state.json")
    log_file = str(tmp_path / "log.txt")
    rc = mbl.main(run_number=1, total_runs=9, state_path=state_file,
                  log_path=log_file, api_key=None, email_cfg={}, no_schedule=True)
    assert rc == 1
