import numpy as np
from procta_yanshee.config import VerifierSettings, DetectionSettings
from procta_yanshee.detector import Observation
from procta_yanshee.verifier import Verifier

BOX = np.array([100, 100, 200, 300.0])

def ob(phone=False, near=None, ratio=0.0, tid=1, view=0):
    near = phone if near is None else near
    return Observation((view, tid), BOX, near, phone, ratio)

def run(cfg, timeline, fps=10, view_of=lambda t: 0):
    v = Verifier(VerifierSettings(config=cfg), DetectionSettings())
    acts = []
    t = 0.0
    for dur, kw in timeline:
        for _ in range(int(dur * fps)):
            vw = view_of(t)
            acts += v.update(t, vw, [ob(view=vw, **kw)] if kw is not None else [])
            t += 1 / fps
    acts += v.finish(t)
    return v, acts

def test_phone_continuous():
    tl = [(5, {}), (6, dict(phone=True)), (5, {})]
    v0, _ = run("B0", tl)
    v3, _ = run("B3", tl)
    e1_0 = [a for a in v0.alerts if a.event == "E1_phone"]
    e1_3 = [a for a in v3.alerts if a.event == "E1_phone"]
    assert len(e1_0) == 2, len(e1_0)          # 6 s with 5 s cooldown
    assert len(e1_3) == 1
    a = e1_3[0]
    assert 5 + 1.9 <= a.open_t <= 5 + 3.2, a.open_t   # needs >=70% positive frames in the 3 s window
    assert a.close_t is not None

def test_phone_visible_not_near_is_context():
    tl = [(5, {}), (8, dict(phone=True, near=False)), (3, {})]
    v1, _ = run("B1", tl); v2, _ = run("B2", tl)
    assert len([a for a in v1.alerts if a.event == "E1_phone"]) == 1
    assert len([a for a in v2.alerts if a.event == "E1_phone"]) == 0

def test_short_glance_never_alerts_b3_but_b0_does():
    tl = [(4, {})] + [(0.5, dict(ratio=0.6)), (5, {})] * 2
    v0, _ = run("B0", tl); v3, _ = run("B3", tl)
    assert len([a for a in v0.alerts if a.event == "E3_head"]) >= 1
    assert len([a for a in v3.alerts if a.event == "E3_head"]) == 0

def test_head_repeat_and_long():
    rep = [(4, {})] + [(1.5, dict(ratio=0.6)), (2, {})] * 3 + [(5, {})]
    v3, _ = run("B3", rep)
    assert len([a for a in v3.alerts if a.event == "E3_head"]) == 1, v3.alerts
    lng = [(4, {}), (6, dict(ratio=0.6)), (4, {})]
    v3, _ = run("B3", lng)
    hs = [a for a in v3.alerts if a.event == "E3_head"]
    assert len(hs) == 1 and "for 5" in hs[0].reason, hs

def test_consolidation():
    tl = [(4, {}), (5, dict(phone=True)), (6, {}), (5, dict(phone=True)), (40, {}), (5, dict(phone=True)), (4, {})]
    v2, _ = run("B2", tl); v3, _ = run("B3", tl)
    n2 = len([a for a in v2.alerts if a.event == "E1_phone"])
    n3 = len([a for a in v3.alerts if a.event == "E1_phone"])
    assert n2 == 3 and n3 == 2, (n2, n3)
    assert max(a.merged for a in v3.alerts) == 1

def test_view_change_freezes_evidence():
    # phone held 6 s continuously, but the robot looks away (view 1) between t=6..14
    view_of = lambda t: 1 if 6 <= t < 14 else 0
    tl = [(4, {}), (16, dict(phone=True)), (4, {})]
    v = Verifier(VerifierSettings(config="B3"), DetectionSettings())
    t, fps = 0.0, 10
    for dur, kw in tl:
        for _ in range(int(dur * fps)):
            vw = view_of(t)
            obs = [ob(view=0, **kw)] if vw == 0 else []   # student only visible in view 0
            v.update(t, vw, obs)
            t += 1 / fps
    v.finish(t)
    a = [x for x in v.alerts if x.event == "E1_phone"]
    assert len(a) == 1
    # 2 s of evidence before looking away is kept (frozen), so it confirms almost immediately on return at t=14
    assert 14.0 <= a[0].open_t <= 14.6, a[0].open_t

def test_wrong_head_calibration_recovers_instead_of_sticking():
    # the student is still turned while the baseline is learned, then looks straight for 70 s, then really
    # turns away for 7 s: before the fix one head alert stayed open forever and hid the real turn
    tl = [(2, dict(ratio=0.6)), (70, dict(ratio=0.0)), (7, dict(ratio=0.6)), (4, dict(ratio=0.0))]
    v3, _ = run("B3", tl)
    heads = [a for a in v3.alerts if a.event == "E3_head"]
    assert v3.recalibrations == 1
    assert heads[0].close_t is not None and heads[0].close_t < 30          # the stuck alert closes
    assert len(heads) == 2 and "for 5" in heads[1].reason and heads[1].open_t > 72   # the real turn is caught
