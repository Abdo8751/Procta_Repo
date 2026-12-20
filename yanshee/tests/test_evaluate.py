import csv
import sys

import evaluate
from procta_yanshee.session import GroundTruthKeys

GT_BASE = [("S1", "E1_phone", 10.0, 18.0), ("S1", "E3_head", 30.0, 40.0), ("S2", "lookalike", 50.0, 56.0)]
GT_E2 = [("S2", "E2_exchange", 70.0, 76.0), ("S3", "E2_exchange", 90.0, 95.0)]
ALERTS = [  # one hit on the phone event, one false alert
    dict(alert_id=1, view=0, track_id=1, seat="S1", event="E1_phone", config="B3", open_t=12.0,
         last_t=17.0, close_t=19.0, reason="", confidence=0.9, merged=0),
    dict(alert_id=2, view=0, track_id=2, seat="S2", event="E3_head", config="B3", open_t=60.0,
         last_t=61.0, close_t=62.0, reason="", confidence=0.7, merged=0),
]


def make_session(d, gt_rows):
    d.mkdir()
    with open(d / "frames.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame_idx", "t", "view", "angle", "moving"])
        for i in range(121):
            w.writerow([i, i * 1.0, 0, 90, 0])
    with open(d / "gt.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seat", "event", "start_t", "end_t"])
        w.writerows(gt_rows)
    with open(d / "alerts_B3.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ALERTS[0]))
        w.writeheader()
        w.writerows(ALERTS)
    return d


def run_evaluate(monkeypatch, session):
    monkeypatch.setattr(sys, "argv", ["evaluate.py", str(session), "--configs", "B3",
                                      "--results", str(session.parent / "results")])
    evaluate.main()
    with open(session / "results.csv") as f:
        return {r["event"]: r for r in csv.DictReader(f)}, (session / "results.md").read_text()


def test_e_key_starts_and_stops_exchange(tmp_path):
    gt = GroundTruthKeys(tmp_path / "gt.csv")
    gt.key("2", 1.0)
    assert gt.key("e", 5.0) == "GT start S2 E2_exchange"
    assert gt.key("e", 9.0) == "GT stop S2 E2_exchange"
    assert gt.rows == [("S2", "E2_exchange", 5.0, 9.0)]


def test_e2_counted_without_changing_e1_e3(tmp_path, monkeypatch):
    without, _ = run_evaluate(monkeypatch, make_session(tmp_path / "a", GT_BASE))
    with_e2, md = run_evaluate(monkeypatch, make_session(tmp_path / "b", GT_BASE + GT_E2))

    # E2 is counted, but has no detector, so everything except the count is '-'
    assert with_e2["E2_exchange"]["events"] == "2"
    assert with_e2["E2_exchange"]["recall"] == "nan"
    assert "| B3 | E2_exchange | 2 | - | - |" in md
    assert "| b | 1 | 1 | 2 | 1 |" in md       # per-session ground-truth counts

    # E1, E3 and ALL are exactly the same with or without E2 ground truth
    for ev in ("E1_phone", "E3_head", "ALL"):
        assert with_e2[ev] == without[ev], ev
    assert without["E1_phone"]["recall"] == "1.0"
    assert without["ALL"]["events"] == "2"


def test_unique_precision_counts_duplicates_as_wrong(tmp_path):
    d = make_session(tmp_path / "u", GT_BASE)
    dup = dict(ALERTS[0], alert_id=3, open_t=16.0)   # second alert on the same phone event
    with open(d / "alerts_B3.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ALERTS[0]))
        w.writeheader()
        w.writerows([ALERTS[0], dup, ALERTS[1]])
    s = evaluate.summarise(evaluate.score_session(d, "B3"), evaluate.duration_h(d))
    assert s["E1_phone"]["alerts"] == 2
    assert s["E1_phone"]["precision"] == 1.0          # the duplicate points at a real event
    assert s["E1_phone"]["unique_precision"] == 0.5   # but only the first alert is a new detection
    assert s["E1_phone"]["dup_per_event"] == 1.0
    assert abs(s["ALL"]["precision"] - 2 / 3) < 1e-9
    assert abs(s["ALL"]["unique_precision"] - 1 / 3) < 1e-9
