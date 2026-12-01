from datetime import datetime
from pathlib import Path

from cogniseq import analyze, simulate
from cogniseq.logger import run_replay
from cogniseq.protocol import ProtocolParser

ROOT = Path(__file__).resolve().parents[1]

GAME = """
HELLO,cogniseq,2.0.0
READY
GAME_START
LEVEL,1,15000
SEQ,1,750
PRESS,1,1,2,1,812
LEVEL_DONE,1,0
LEVEL,2,20000
SEQ,2,1500
PRESS,2,1,2,1,640
PRESS,2,2,3,0,900
MISS,2,WRONG,1
SEQ,2,1500
PRESS,2,1,2,1,700
PRESS,2,2,1,1,1100
LEVEL_DONE,2,1
LEVEL,3,25000
SEQ,3,2250
MISS,3,TIMEOUT,1
garbage line from serial noise
PRESS,3,1,oops
SEQ,3,2250
PRESS,3,1,2,0,500
MISS,3,WRONG,0
GAME_END,2,61234
""".strip().splitlines()


def parse(lines, **kw):
    return ProtocolParser("P01", "baseline", clock=lambda: datetime(2025, 11, 23, 10, 0), **kw).feed_all(lines)


def test_parses_one_complete_game():
    (s,) = parse(GAME)
    row = s.summary()
    assert row["score"] == 2
    assert row["firmware"] == "2.0.0"
    assert row["duration_s"] == 61.23
    assert row["presses"] == 6
    assert row["correct_presses"] == 4
    assert row["wrong_presses"] == 2
    assert row["timeouts"] == 1
    assert row["retries_used"] == 2
    assert row["median_latency_ms"] == 756.0   # correct presses only


def test_retry_presses_are_marked():
    (s,) = parse(GAME)
    flags = [(p.level, p.retry_attempt) for p in s.presses]
    assert flags == [(1, False), (2, False), (2, False), (2, True), (2, True), (3, True)]


def test_incomplete_game_is_not_emitted():
    assert parse(GAME[:-1]) == []


def test_condition_marker_relabels_following_sessions():
    sessions = parse(["# CONDITION POD1-pm"] + GAME)
    assert sessions[0].condition == "POD1-pm"


def test_simulated_log_round_trips_through_logger_and_analysis(tmp_path):
    log = tmp_path / "sim.log"
    simulate.main(["--out", str(log), "--seed", "1"])
    collected = []
    n = run_replay(ProtocolParser("SIM", on_session=collected.append), log)
    assert n == 30 and len(collected) == 30
    assert {s.condition for s in collected} == {"baseline", "POD1-am", "POD1-pm", "POD2-am"}

    import csv
    from cogniseq.protocol import SESSION_FIELDS
    path = tmp_path / "sessions.csv"
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=SESSION_FIELDS)
        w.writeheader()
        w.writerows(s.summary() for s in collected)

    df, legacy = analyze.load_sessions(path)
    assert not legacy
    base = analyze.split_baseline(df, 5)
    assert base.sum() == 12
    ch = analyze.change_from_baseline(df, base)
    # the simulated inattentive block should be flagged on span
    flagged = ch[(ch.block == "POD1-pm") & (ch.metric.str.startswith("Span"))]
    assert flagged.flag.all()


def test_legacy_v1_csv_loads_without_latency():
    df, legacy = analyze.load_sessions(ROOT / "data/sample/pilot_sessions_2025-11-23_v1.csv")
    assert legacy
    assert len(df) == 46
    assert df["median_latency_ms"].isna().all()
