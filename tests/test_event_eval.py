"""Handoff metrics (procta/event_eval.py), common labels and the dataset adapters."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from procta import event_eval as E  # noqa: E402
from procta.adapters import oep, procta_gt  # noqa: E402
from procta.labels import read_alerts, read_labels, write_labels  # noqa: E402


def lab(s, ev, a, b, tag="", inc=""):
    return {"student_id": s, "event": ev, "start_s": a, "end_s": b, "lookalike_tag": tag, "incident": inc}


def al(s, ev, t0, t):
    return {"student_id": s, "event": ev, "t_start": t0, "t_alert": t, "confidence": 0.8}


def test_matching_duplicates_false_alerts_and_delay():
    labels = [lab("A", "E1", 10, 20, inc="1"), lab("A", "E1", 30, 40, inc="1"),     # one incident, two rounds
              lab("B", "E3", 50, 56), lab("C", "E1", 5, 15, tag="calculator")]
    alerts = [al("A", "E1", 11, 13), al("A", "E1", 31, 33),        # match + duplicate (same incident)
              al("B", "E3", 57, 57.5),                              # within +-2 s of the end: match
              al("C", "E1", 6, 8),                                  # look-alike: false, tagged
              al("D", "E1", 70, 72)]                                # bystander: false, "other"
    s = E.score_session(labels, alerts)
    assert (s["E1"]["matched"], s["E1"]["duplicates"], s["E1"]["false"], s["E1"]["events"]) == (1, 1, 2, 1)
    assert dict(s["E1"]["false_by_tag"]) == {"calculator": 1, "other": 1}
    assert s["E1"]["lookalikes_flagged"] == 1 and s["E3"]["matched"] == 1
    m = E.summarize([{"scores": s, "duration_s": 3600}])
    assert m["ALL"]["precision"] == 2 / 5 and m["ALL"]["recall"] == 1.0
    assert m["ALL"]["false_per_hour"] == 2.0 and m["E1"]["duplicates_per_match"] == 1.0
    assert m["E1"]["delay_median_s"] == 3.0                     # 13 - 10


def test_bootstrap_interval_contains_the_estimate():
    s1 = E.score_session([lab("A", "E1", 0, 10)], [al("A", "E1", 1, 3)])
    s2 = E.score_session([lab("A", "E1", 0, 10)], [al("Z", "E1", 1, 3)])
    sess = [{"scores": s1, "duration_s": 600}, {"scores": s2, "duration_s": 600}]
    ci = E.bootstrap(sess, n=300)
    assert ci["recall"][0] <= 0.5 <= ci["recall"][1]


def test_label_files_and_procta_gt_adapter(tmp_path):
    gt = [{"event_type": "phone_in_hand", "start_s": "10", "end_s": "20", "seat": "R1S1", "note": "inc=2 phone_repeat 1/3"},
          {"event_type": "material_exchange", "start_s": "5", "end_s": "8", "seat": "R1S5+R1S4", "note": ""},
          {"event_type": "lookalike_authorised_exchange", "start_s": "30", "end_s": "34", "seat": "R2S3+INV", "note": ""}]
    p = write_labels(tmp_path / "s.csv", procta_gt.convert(gt))
    rows = read_labels(p)
    assert rows[0]["event"] == "E1" and rows[0]["incident"] == "inc=2"
    assert rows[1]["student_id"] == "R1S4+R1S5"                  # pair, order-free
    assert rows[2]["student_id"] == "R2S3" and rows[2]["lookalike_tag"] == "invigilator hand-over"
    a = tmp_path / "alerts.csv"
    a.write_text("track_id,event_type,t_alert,t_start,confidence\nR1S5+R1S4,material_exchange,7,6,0.5\n"
                 "R1S1,raised_hand,3,3,0.9\n")
    assert read_alerts(a) == [{"student_id": "R1S4+R1S5", "event": "E2", "t_start": 6.0, "t_alert": 7.0,
                               "confidence": 0.5}]


def test_oep_gt_parser_needs_an_explicit_type_map():
    text = "0105 0130 4\n02:10 02:40 2\n200 230 1\n"
    rows, skipped = oep.parse_gt(text, "subj01", type_map={"4": "E1", "2": "E3", "1": "books"})
    assert [(r["event"], r["start_s"], r["end_s"]) for r in rows] == [("E1", 65, 90), ("E3", 130, 160)]
    assert skipped == ["1"]
    try:
        oep.parse_gt(text, "subj01")
        assert False, "numeric codes must not be guessed"
    except ValueError:
        pass
    named, _ = oep.parse_gt("0:10 0:20 Search Phone\n", "s")
    assert named[0]["event"] == "E1"
