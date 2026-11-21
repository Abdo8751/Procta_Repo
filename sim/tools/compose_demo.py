"""Demo video: what the robot saw, what it decided, and what it caught or missed - and why.

  python sim/tools/compose_demo.py [--dir results/sim_demo_v2] [--compare results/sim_runs/showcase_B]

Inputs (written by a run with "snapshots_s" and "movie" in run_config): procta_demo.mp4 (Webots
follow camera; the movie recorder does not capture Display overlays), snapshots/<t>s.jpg (the
robot's in-sim display + map), gt_*.csv, alerts.csv, signals.tsv, view.tsv, decisions.tsv,
trace.tsv, scenario_*.json. --compare: a run of the same scenario in another condition (its
alerts are scored for the closing card).

Frame (1920x1080): robot camera with PROCTA's boxes / confirmation bars / decision panel | 3D view;
a caption for every outcome; map | every scripted event with a timeline (in view, detected, alert)
and its status - CAUGHT (how, delay), MISSED (why: out of view, detector, too short, dim, far),
correctly ignored lookalike, FALSE ALERT | score and the robot's decision log.
Intro and closing cards. -> <dir>/procta_demo_final.mp4 (H.264), 1 s of video = 1 s of sim time.
"""

import argparse
import bisect
import csv
import json
import math
import subprocess
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sim"))
import hall_layout as H  # noqa: E402

W, HT = 1920, 1080
FONT = cv2.FONT_HERSHEY_SIMPLEX
WHITE, GREY, DIM = (240, 240, 240), (150, 150, 150), (90, 90, 90)
GREEN, RED, YELLOW, BLUE, ORANGE, TEAL = (90, 200, 90), (70, 70, 235), (0, 210, 255), (230, 160, 60), (0, 140, 255), (200, 200, 80)
BG, PANEL = (24, 24, 24), (36, 36, 36)
GRACE_S = 4.0            # an alert counts for an event until this long after it ended

WHAT = {"phone_in_hand": "phone", "head_turned": "head turn", "material_exchange": "pass paper",
        "lookalike_calculator": "calculator", "lookalike_clock": "looks at clock", "lookalike_glance": "short glance",
        "lookalike_authorised_exchange": "paper to invigilator", "lookalike_hands_lap": "hands in lap",
        "lookalike_calculator_lap": "calculator under desk", "lookalike_fidget": "normal movement",
        "lookalike_single_look": "single look", "cheat_sheet": "cheat sheet",
        "lookalike_looking_around": "looks around a lot", "lookalike_borrow": "borrows a pen"}
ALERT_TYPES = {"phone_in_hand": {"phone_in_hand", "looking_down"}, "head_turned": {"head_turned"},
               "cheat_sheet": {"looking_down", "head_turned", "phone_in_hand"},
               "lookalike_looking_around": {"head_turned", "looking_down"},
               "lookalike_borrow": {"material_exchange"},
               "material_exchange": {"material_exchange"}, "lookalike_calculator": {"phone_in_hand"},
               "lookalike_clock": {"head_turned"}, "lookalike_glance": {"head_turned"},
               "lookalike_authorised_exchange": {"material_exchange", "head_turned"},
               "lookalike_hands_lap": {"phone_in_hand"}, "lookalike_calculator_lap": {"phone_in_hand"},
               "lookalike_fidget": {"phone_in_hand", "head_turned"},
               "lookalike_single_look": {"head_turned"}}
FALSE_WHY = {"lookalike_calculator": "calculator taken for a phone", "lookalike_clock": "clock glance judged a head turn",
             "lookalike_glance": "short glance judged a head turn",
             "lookalike_authorised_exchange": "hand-over to the invigilator flagged",
             "lookalike_hands_lap": "hands in the lap taken for a phone",
             "lookalike_calculator_lap": "calculator under the desk taken for a phone",
             "lookalike_fidget": "everyday movement taken for cheating", "lookalike_single_look": "one look judged cheating",
             "lookalike_looking_around": "restless looking around judged suspicious",
             "lookalike_borrow": "borrowing a pen taken for an exchange"}
LAP_CHECKS = {"lookalike_hands_lap", "lookalike_calculator_lap"}   # "checked from the side" only if it walked there
IGNORED_WHY = {"lookalike_calculator": "calculator is permitted", "lookalike_clock": "context: looking at the clock",
               "lookalike_glance": "shorter than the 3 s confirmation",
               "lookalike_authorised_exchange": "context: invigilator takes the sheet",
               "lookalike_hands_lap": "robot checked from the side: no phone",
               "lookalike_calculator_lap": "robot checked from the side: a calculator, permitted",
               "lookalike_fidget": "everyday movement, too brief or too inconsistent to confirm", "lookalike_single_look":
                   "context: a head turn counts only when repeated",
               "lookalike_looking_around": "glances too short to confirm",
               "lookalike_borrow": "pass too short / not seen as an exchange"}


def text(img, s, org, scale=0.5, col=WHITE, th=1):
    cv2.putText(img, s, org, FONT, scale, col, th, cv2.LINE_AA)


def fit(s, scale, width):
    while s and cv2.getTextSize(s, FONT, scale, 1)[0][0] > width:
        s = s[:-2]
    return s


def wrap(s, scale, width):
    out, cur = [], ""
    for w in s.split():
        nxt = (cur + " " + w).strip()
        if cv2.getTextSize(nxt, FONT, scale, 1)[0][0] > width and cur:
            out.append(cur)
            cur = w
        else:
            cur = nxt
    return out + ([cur] if cur else [])


def seats_of(s):
    return [x for x in s.split("+") if x != "INV"]


def short_seat(s):
    return s.replace("+INV", "").replace("INV+", "")


# ---------------------------------------------------------------- run analysis
def how_from_state(state):
    if state.startswith("RE-OBSERVE"):
        return "walked to " + state.split("->")[-1].strip()
    if "look:" in state:
        return "turned to look"
    if "OVERVIEW" in state:
        return "seen in the front sweep"
    if state.startswith(("OBSERVE", "PATROL")):
        return "seen on patrol"
    return state.split(" ")[0].lower() or "seen"


FIDGETS = {"n": 0}      # everyday movements (v3): counted, not listed one by one


def load_run(d):
    d = Path(d)
    gt = list(csv.DictReader(open(next(d.glob("gt_*.csv")), encoding="utf-8")))
    FIDGETS["n"] = sum(1 for g in gt if g["event_type"] == "lookalike_fidget")
    gt = [g for g in gt if g["event_type"] != "lookalike_fidget"]       # an alert on one counts as a false alert
    for g in gt:
        g["start"], g["end"] = float(g["start_s"]), float(g["end_s"])
        g["seats"] = seats_of(g["seat"])
        g["target"] = not g["event_type"].startswith("lookalike")
    alerts = []
    if (d / "alerts.csv").exists():
        for a in csv.DictReader(open(d / "alerts.csv", encoding="utf-8")):
            alerts.append({"t": float(a["t_alert"]), "t0": float(a["t_start"]), "seats": seats_of(a["track_id"]),
                           "seat": a["track_id"], "type": a["event_type"], "how": how_from_state(a.get("state", "")),
                           "conf": float(a["confidence"])})
    alerts.sort(key=lambda a: a["t"])
    walks = []                                        # the robot's checks from beside a student
    if (d / "robot_metrics.json").exists():
        walks = json.loads((d / "robot_metrics.json").read_text(encoding="utf-8")).get("reobservations", [])
    for g in gt:
        g["alert"] = None
        g["ignored_why"] = IGNORED_WHY.get(g["event_type"], "")
        if g["event_type"] in LAP_CHECKS and not any(
                w["seat"] in g["seats"] and w.get("t_arrived") is not None
                and g["start"] - 1 <= w["t_arrived"] <= g["end"] + GRACE_S for w in walks):
            g["ignored_why"] = "no phone seen, so no alert (the robot did not walk there)"
    extra = []
    for a in alerts:                                  # each alert to the first open matching event (targets first)
        m = next((g for g in sorted(gt, key=lambda g: not g["target"])
                  if g["alert"] is None and set(a["seats"]) & set(g["seats"]) and a["type"] in ALERT_TYPES[g["event_type"]]
                  and g["start"] - 1 <= a["t"] <= g["end"] + GRACE_S), None)
        if m is not None:
            m["alert"] = a
            continue
        rep_of = next((g for g in gt if g["target"] and g["alert"] is not None and set(a["seats"]) & set(g["seats"])
                       and a["type"] in ALERT_TYPES[g["event_type"]] and g["start"] - 1 <= a["t"] <= g["end"] + GRACE_S), None)
        if rep_of is not None:                        # a further alert on a cheater, while still cheating: not false
            rep_of.setdefault("repeats", []).append(a)
        else:
            extra.append(a)
    for g in gt:                                      # rounds of one student: one alert covers them all
        g["covered"] = None
        if g["target"] and g["alert"] is None:
            g["covered"] = next((h["alert"] for h in gt if h["target"] and h["alert"] and h["seats"] == g["seats"]
                                 and h["event_type"] == g["event_type"]), None)
    return gt, extra


def incidents(gt):
    """Cheating students: target rounds grouped by (seats, event type) -> {key: [rows]}."""
    out = {}
    for g in gt:
        if g["target"]:
            out.setdefault((tuple(sorted(g["seats"])), g["event_type"]), []).append(g)
    return out


def caught_incidents(gt, t=1e9):
    return sum(1 for rows in incidents(gt).values() if any(g["alert"] and g["alert"]["t"] <= t for g in rows))


def read_frames(path, signals=False):
    out = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            t, _, rest = line.partition("\t")
            items = rest.split()
            if signals:
                out.append((float(t), {(k.split("|")[0], k.split("|")[1]) for k in items}))
            else:
                out.append((float(t), set(items)))
    return out


def trace(d):
    rows = list(csv.DictReader(open(d / "trace.tsv", encoding="utf-8"), delimiter="\t"))
    for r in rows:
        r["t"], r["x"], r["y"] = float(r["t"]), float(r["x"]), float(r["y"])
    return rows


def scenario_json(d):
    try:
        return json.loads(next(d.glob("scenario_*.json")).read_text(encoding="utf-8"))
    except (StopIteration, ValueError):
        return {}


def dim_periods(scn):
    out = []
    for L in scn.get("lights", []):
        try:
            if float(L.get("level", 1)) < 1:
                out.append((float(L["start"]), float(L["end"])))
        except (KeyError, TypeError, ValueError):
            pass
    return out


def explain(gt, view, sig, tr, dim):
    """Facts per event: share of frames in view / detected, distance, what the robot was doing."""
    vt = [t for t, _ in view]
    st = [t for t, _ in sig]
    for g in gt:
        a, b = g["start"], g["end"]
        win = view[bisect.bisect_left(vt, a):bisect.bisect_right(vt, b)]
        n = max(len(win), 1)
        types = ALERT_TYPES[g["event_type"]]
        g["view_t"] = [t for t, s in win if set(g["seats"]) & s]
        g["det_t"] = [t for t, keys in sig[bisect.bisect_left(st, a):bisect.bisect_right(st, b)]
                      if any((s, ty) in keys for s in g["seats"] for ty in types)]
        g["in_view"], g["detected"] = len(g["view_t"]) / n, len(g["det_t"]) / n
        mid = [r for r in tr if a <= r["t"] <= b] or tr[:1]
        sx, sy = H.student_xy(g["seats"][0]) if g["seats"] else (0, 0)
        g["dist"] = sum(math.hypot(r["x"] - sx, r["y"] - sy) for r in mid) / len(mid)
        busy = Counter(r["detail"] for r in mid if r["state"] == "RE-OBSERVE")
        g["busy"] = busy.most_common(1)[0][0] if busy and sum(busy.values()) > len(mid) / 3 else ""
        g["dim"] = any(a < e and s < b for s, e in dim)
        g["why"] = miss_reason(g)


def miss_reason(g):
    parts = []
    if g["end"] - g["start"] < 5:
        parts.append(f"only {g['end'] - g['start']:.0f} s long")
    if g["in_view"] < 0.4:
        parts.append(f"in view {g['in_view']:.0%}" + (f" (robot walking to {g['busy'].split('->')[0].strip()})" if g["busy"] else ""))
    elif g["detected"] < 0.3:
        parts.append(f"in view {g['in_view']:.0%}, detected {g['detected']:.0%}")
    else:
        parts.append(f"detected {g['detected']:.0%} - not 3 s / 60 %")
    if g["dim"]:
        parts.append("dim light")
    if g["dist"] > 7:
        parts.append(f"{g['dist']:.0f} m away")
    return ", ".join(parts)


def share(ts, g, t, period=0.064):
    n = max((min(t, g["end"]) - g["start"]) / period, 1)
    return min(1.0, sum(1 for x in ts if x <= t) / n)


def status(g, t):
    """(label, colour) of an event at video time t."""
    a = g["alert"]
    if t < g["start"]:
        return "upcoming", DIM
    if g["target"]:
        if a and a["t"] <= t:
            return f"CAUGHT +{a['t'] - g['start']:.0f} s - {a['how']}", GREEN
        c = g.get("covered")
        if c is not None and t > g["end"] + GRACE_S:
            if c["t"] <= t:
                return f"same student: part of the alert at {c['t']:.0f} s", GREEN
            return ("seen - PROCTA waits for a repeat" if g["event_type"] == "head_turned"
                    else "same student - alert follows"), YELLOW
        if t <= g["end"] + GRACE_S:
            return f"happening - in view {share(g['view_t'], g, t):.0%}, detected {share(g['det_t'], g, t):.0%}", YELLOW
        return "MISSED - " + g["why"], RED
    if a and a["t"] <= t:
        return f"FALSE ALERT - {FALSE_WHY[g['event_type']]} ({a['how']})", ORANGE
    if t <= g["end"] + GRACE_S:
        return "happening (allowed behaviour)", TEAL
    return "correctly ignored - " + g["ignored_why"], BLUE


# ---------------------------------------------------------------- drawing
class Composer:
    def __init__(self, gt, extra, decisions, tr, duration, cond_label, compare=None):
        self.gt, self.extra, self.dec, self.tr = gt, extra, decisions, tr
        self.duration, self.cond_label, self.compare = duration, cond_label, compare
        self.captions = []                          # (t, text, colour)
        for g in gt:
            seat, what = short_seat(g["seat"]), WHAT[g["event_type"]]
            if g["alert"] and g["target"]:
                self.captions.append((g["alert"]["t"], f"CAUGHT: {seat} {what} - {g['alert']['how']}, "
                                                       f"{g['alert']['t'] - g['start']:.0f} s after it began", GREEN))
            elif g["alert"]:
                self.captions.append((g["alert"]["t"], f"FALSE ALERT: {seat} {what} - {FALSE_WHY[g['event_type']]}", ORANGE))
            elif g["target"] and g.get("covered"):
                pass
            elif g["target"]:
                self.captions.append((g["end"] + GRACE_S, f"MISSED: {seat} {what} - {g['why']}", RED))
            else:
                self.captions.append((g["end"] + GRACE_S, f"Correctly ignored: {seat} {what} - "
                                                           f"{g["ignored_why"]}", BLUE))
        for a in extra:
            self.captions.append((a["t"], f"FALSE ALERT: {a['seat']} {WHAT.get(a['type'], a['type'])} - "
                                          f"nothing happened there (detector noise)", ORANGE))
        self.captions.sort(key=lambda c: c[0])
        self.cum = [(0.0, 0.0)]                     # walked distance over time
        for p, q in zip(tr, tr[1:]):
            self.cum.append((q["t"], self.cum[-1][1] + math.hypot(q["x"] - p["x"], q["y"] - p["y"])))
        self.cum_t = [c[0] for c in self.cum]
        self.tr_t = [r["t"] for r in tr]

    def walked(self, t):
        return self.cum[max(0, bisect.bisect_right(self.cum_t, t) - 1)][1]

    def state(self, t):
        r = self.tr[max(0, bisect.bisect_right(self.tr_t, t) - 1)]
        return f"{r['state']} {r['detail']}".strip()

    def frame(self, t, hud, cam, mp):
        img = np.full((HT, W, 3), BG, np.uint8)
        text(img, "PROCTA  -  Unitree G1 invigilator robot (Webots)", (16, 30), 0.75, WHITE, 2)
        text(img, self.cond_label, (700, 29), 0.55, GREY)
        text(img, f"t = {t:5.1f} s / {self.duration:.0f} s", (1690, 30), 0.65, WHITE)
        img[44:584, 0:960] = hud
        img[44:584, 960:1920] = cam
        for right, s in ((956, "robot head camera + PROCTA"), (1916, "3D view")):   # bottom right: the HUD's
            (tw, _), _ = cv2.getTextSize(s, FONT, 0.45, 1)                        # alert list is bottom left
            x = right - tw - 4
            cv2.rectangle(img, (x - 4, 560), (x + tw + 4, 580), (0, 0, 0), -1)
            text(img, s, (x, 575), 0.45, GREY)
        cur = [c for c in self.captions if c[0] <= t < c[0] + 7]    # the latest outcome, for 7 s
        cv2.rectangle(img, (0, 584), (W, 628), PANEL, -1)
        if cur:
            _, s, col = cur[-1]
            cv2.rectangle(img, (0, 584), (12, 628), col, -1)
            text(img, fit(s, 0.75, W - 40), (26, 615), 0.75, col, 2)
        else:
            text(img, f"robot: {self.state(t)}", (26, 614), 0.6, GREY)
        img[634:1078, 4:254] = mp
        self.events_panel(img, t, 264, 634, 1400, 1078)
        self.right_panel(img, t, 1410, 634, 1916, 1078)
        return img

    def events_panel(self, img, t, x0, y0, x1, y1):
        cv2.rectangle(img, (x0, y0), (x1, y1), PANEL, -1)
        gx0, gx1 = x0 + 250, x0 + 700
        text(img, "scripted events (ground truth)", (x0 + 8, y0 + 18), 0.5, WHITE)
        text(img, "bar = event   blue = in view   yellow = detected   red = alert", (gx0, y0 + 18), 0.4, GREY)
        rows = self.gt + [{"extra": a} for a in self.extra if a["t"] <= t]
        rh = min(30, (y1 - y0 - 30) // max(len(rows), 1))

        def X(s):
            return int(gx0 + (gx1 - gx0) * min(max(s, 0), self.duration) / self.duration)

        for i, g in enumerate(rows):
            mid = y0 + 30 + i * rh + rh // 2
            if "extra" in g:
                a = g["extra"]
                text(img, a["seat"], (x0 + 8, mid + 5), 0.45, ORANGE)
                text(img, WHAT.get(a["type"], a["type"]), (x0 + 100, mid + 5), 0.42, ORANGE)
                cv2.line(img, (gx0, mid), (gx1, mid), (55, 55, 55), 1)
                cv2.drawMarker(img, (X(a["t"]), mid), RED, cv2.MARKER_DIAMOND, 11, 2)
                text(img, "FALSE ALERT - nothing happened there (detector noise)", (gx1 + 12, mid + 5), 0.42, ORANGE)
                continue
            lbl, col = status(g, t)
            text(img, fit(short_seat(g["seat"]), 0.45, 88), (x0 + 8, mid + 5), 0.45, WHITE if t >= g["start"] else GREY)
            text(img, fit(WHAT[g["event_type"]] + ("" if g["target"] else " (allowed)"), 0.42, 145), (x0 + 100, mid + 5),
                 0.42, WHITE if g["target"] else (180, 180, 180))
            cv2.line(img, (gx0, mid), (gx1, mid), (55, 55, 55), 1)
            a, b = X(g["start"]), max(X(g["end"]), X(g["start"]) + 2)
            cv2.rectangle(img, (a, mid - 7), (b, mid + 7), (120, 120, 120) if g["target"] else (80, 80, 80), 1)
            now = min(X(t), b)
            if now > a:
                cv2.rectangle(img, (a + 1, mid - 6), (now, mid + 6), (64, 64, 64), -1)
            for s in g["view_t"]:
                if s <= t:
                    cv2.line(img, (X(s), mid - 6), (X(s), mid - 1), BLUE, 1)
            for s in g["det_t"]:
                if s <= t:
                    cv2.line(img, (X(s), mid + 1), (X(s), mid + 6), YELLOW, 1)
            if g["alert"] and g["alert"]["t"] <= t:
                cv2.drawMarker(img, (X(g["alert"]["t"]), mid), RED, cv2.MARKER_DIAMOND, 11, 2)
            text(img, fit(lbl, 0.42, x1 - gx1 - 20), (gx1 + 12, mid + 5), 0.42, col)
        cx = X(t)
        cv2.line(img, (cx, y0 + 26), (cx, y0 + 30 + len(rows) * rh), WHITE, 1)

    def right_panel(self, img, t, x0, y0, x1, y1):
        cv2.rectangle(img, (x0, y0), (x1, y1), PANEL, -1)
        tg = list(incidents(self.gt).values())
        lk = [g for g in self.gt if not g["target"]]
        caught = caught_incidents(self.gt, t)
        missed = sum(1 for rows in tg if not any(g["alert"] for g in rows) and t > max(g["end"] for g in rows) + GRACE_S)
        false = sum(1 for g in lk if g["alert"] and g["alert"]["t"] <= t) + sum(1 for a in self.extra if a["t"] <= t)
        ignored = sum(1 for g in lk if not g["alert"] and t > g["end"] + GRACE_S)
        text(img, "score so far", (x0 + 10, y0 + 20), 0.5, WHITE)
        for i, (lbl, v, col) in enumerate((("caught", f"{caught} / {len(tg)}", GREEN), ("missed", str(missed), RED),
                                           ("false alerts", str(false), ORANGE),
                                           ("lookalikes ignored", f"{ignored} / {len(lk)}", BLUE),
                                           ("walked", f"{self.walked(t):.0f} m", GREY))):
            yy = y0 + 46 + i * 24
            text(img, lbl, (x0 + 10, yy), 0.5, GREY)
            text(img, v, (x0 + 200, yy), 0.6, col, 2)
        y = y0 + 176
        text(img, "robot decisions", (x0 + 10, y), 0.5, WHITE)
        lines = []
        for td, s in [x for x in self.dec if x[0] <= t][-7:]:
            w = wrap(f"{td:5.1f}s {s}", 0.4, x1 - x0 - 24)
            lines += [(w[0], s)] + [("      " + x, s) for x in w[1:]]
        for k, (s, full) in enumerate(lines[-11:]):
            col = GREEN if "CONFIRMED" in full else GREY if "REJECTED" in full else YELLOW
            text(img, s, (x0 + 12, y + 22 + k * 22), 0.4, col)

    # ------------------------------------------------------------ cards
    @staticmethod
    def card(title, body):
        img = np.full((HT, W, 3), BG, np.uint8)
        text(img, title, (120, 130), 1.3, WHITE, 2)
        y = 200
        for s, col, scale in body:
            if s == "":
                y += 14
                continue
            text(img, s, (120, y), scale, col, 2 if scale >= 0.75 else 1)
            y += int(44 * scale + 8)
        return img

    def intro(self):
        inc = incidents(self.gt)
        lk = sorted({WHAT[g["event_type"]] for g in self.gt if not g["target"]})
        return self.card("PROCTA in simulation: what the robot catches - and what it misses", [
            (f"{self.duration:.0f} s exam, 30 students, one Unitree G1 robot.   {self.cond_label}", WHITE, 0.75),
            ("", None, 0),
            ("Robot: watch the hall from the front; turn to look at a head turn; for hands below the desk walk to", GREY, 0.65),
            ("the aisle beside the student (never closer than 1 m) and look down at the lap; then back to the front.", GREY, 0.65),
            ("PROCTA alerts a phone after 1.5 s, a paper pass after 1 s, a head turn only when it is repeated;", GREY, 0.65),
            ("allowed objects and looks (calculator, clock, hand-over to the invigilator) never alert.", GREY, 0.65),
            ("", None, 0),
            (f"Scripted: {len(inc)} cheating students and {len(self.gt) - sum(len(r) for r in inc.values())} allowed "
             f"lookalikes ({', '.join(lk)}).", WHITE, 0.65),
            ("Phones are hidden in the lap: from the front the robot only sees hands below the desk.", WHITE, 0.65),
            ("", None, 0),
            ("Colours:   CAUGHT", GREEN, 0.7), ("           MISSED (with the reason)", RED, 0.7),
            ("           FALSE ALERT", ORANGE, 0.7), ("           allowed behaviour correctly ignored", BLUE, 0.7),
            ("           event happening now", YELLOW, 0.7),
        ])

    def outro(self):
        inc = incidents(self.gt)
        lk = [g for g in self.gt if not g["target"]]
        hit = {k: next(g for g in rows if g["alert"]) for k, rows in inc.items() if any(g["alert"] for g in rows)}
        false = [g for g in lk if g["alert"]] + self.extra
        body = [(f"Caught {len(hit)} of {len(inc)} cheating students,  {len(false)} false alert(s),  "
                 f"{sum(1 for g in lk if not g['alert'])} of {len(lk)} lookalikes ignored,  "
                 f"walked {self.walked(1e9):.0f} m", WHITE, 0.8)]
        if FIDGETS["n"]:
            body.append((f"All students also made {FIDGETS['n']} everyday movements (stretching, touching the face, "
                         f"scratching, arranging papers ...); every alert on one is counted as a false alert above.", GREY, 0.62))
        body += [("", None, 0), ("Picked up well", GREEN, 0.75)]
        for g in hit.values():
            first = min(r["start"] for r in inc[(tuple(sorted(g["seats"])), g["event_type"])])
            nrep = sum(len(r.get("repeats", [])) for r in inc[(tuple(sorted(g["seats"])), g["event_type"])])
            more = f", +{nrep} repeat alert{'s' if nrep > 1 else ''} while still cheating" if nrep else ""
            body.append((f"   {g['seat']} {WHAT[g['event_type']]}: {g['alert']['how']}, {g['alert']['t'] - first:.0f} s "
                         f"after it began ({g['dist']:.0f} m away, in view {g['in_view']:.0%}){more}", GREY, 0.68))
        for g in lk:
            if not g["alert"]:
                body.append((f"   {short_seat(g['seat'])} {WHAT[g['event_type']]}: not alerted - "
                             f"{g["ignored_why"]}", GREY, 0.68))
        body += [("", None, 0), ("Struggled with", RED, 0.75)]
        for k, rows in inc.items():
            if k not in hit:
                g = rows[-1]
                body.append((f"   {g['seat']} {WHAT[g['event_type']]} missed: {g['why']}", GREY, 0.68))
        for g in lk:
            if g["alert"]:
                body.append((f"   {short_seat(g['seat'])} {WHAT[g['event_type']]}: FALSE ALERT - "
                             f"{FALSE_WHY[g['event_type']]} ({g['alert']['how']})", GREY, 0.68))
        for a in self.extra:
            body.append((f"   {a['seat']} {WHAT.get(a['type'], a['type'])}: FALSE ALERT - detector noise", GREY, 0.68))
        if self.compare:
            cgt, cextra, clabel = self.compare
            cc = caught_incidents(cgt)
            cf = sum(1 for g in cgt if not g["target"] and g["alert"]) + len(cextra)
            body += [("", None, 0), (f"Same exam, {clabel}: caught {cc} of {len(inc)}, {cf} false alert(s)", YELLOW, 0.65)]
            chit = {k for k, rows in incidents(cgt).items() if any(g["alert"] for g in rows)}
            if chit - set(hit):
                body.append((f"   caught only by {clabel.split(' (')[0]}: {', '.join(k[0][0] for k in chit - set(hit))}"
                             f" (with {cf} false alerts, many of its catches are chance)", GREY, 0.68))
            if set(hit) - chit:
                body.append((f"   caught only by this rule: {', '.join(k[0][0] for k in set(hit) - chit)}", GREY, 0.68))
        body += [("", None, 0), ("One scripted exam - an illustration, not the evaluation (20 test exams: docs/experiment.md).",
                                 DIM, 0.55)]
        return self.card("Result of this exam", body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/sim_demo_v2")
    ap.add_argument("--compare", help="run dir of the same scenario in another condition (closing card)")
    ap.add_argument("--compare-label", default="condition B (temporal confirmation, no re-observation)")
    ap.add_argument("--label", default="condition C: overview from the front + active re-observation")
    args = ap.parse_args()
    d = ROOT / args.dir
    gt, extra = load_run(d)
    tr = trace(d)
    scn = scenario_json(d)
    explain(gt, read_frames(d / "view.tsv"), read_frames(d / "signals.tsv", signals=True), tr, dim_periods(scn))
    decisions = []
    if (d / "decisions.tsv").exists():
        for line in (d / "decisions.tsv").read_text(encoding="utf-8").splitlines():
            t, _, s = line.partition("\t")
            decisions.append((float(t), s))
    compare = None
    if args.compare:
        cgt, cextra = load_run(ROOT / args.compare)
        compare = (cgt, cextra, args.compare_label)
    duration = float(scn.get("duration", max(g["end"] for g in gt)))
    comp = Composer(gt, extra, decisions, tr, duration, args.label, compare)

    snaps = sorted((float(p.stem[:-1]), p) for p in (d / "snapshots").glob("*s.jpg"))
    times = [t for t, _ in snaps]
    cap = cv2.VideoCapture(str(d / "procta_demo.mp4"))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    raw = d / "demo_raw.avi"
    out = cv2.VideoWriter(str(raw), cv2.VideoWriter_fourcc(*"MJPG"), fps, (W, HT))
    intro = comp.intro()
    for _ in range(int(9 * fps)):
        out.write(intro)
    cache, i, hud, cam, mp = {}, 0, None, None, None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        t = i / fps
        i += 1
        k = max(0, bisect.bisect_right(times, t) - 1)
        if k not in cache:
            img = cv2.imread(str(snaps[k][1]))
            cache = {k: (cv2.resize(img[:, :960], (960, 540), interpolation=cv2.INTER_AREA),
                         cv2.resize(img[:, 960:], (250, 444), interpolation=cv2.INTER_AREA))}
        hud, mp = cache[k]
        cam = cv2.resize(frame, (960, 540), interpolation=cv2.INTER_AREA)
        out.write(comp.frame(t, hud, cam, mp))
        if i % int(fps * 30) == 0:
            print(f"  {t:.0f} s")
    last = comp.frame(i / fps + GRACE_S, hud, cam, mp)        # every outcome decided
    for _ in range(int(3 * fps)):
        out.write(last)
    outro = comp.outro()
    for _ in range(int(16 * fps)):
        out.write(outro)
    out.release()
    cv2.imwrite(str(d / "demo_outro.jpg"), outro)
    cv2.imwrite(str(d / "demo_frame.jpg"), last)
    import imageio_ffmpeg
    final = d / "procta_demo_final.mp4"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(raw), "-vcodec", "libx264",
                    "-crf", "24", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(final)],
                   check=True)
    raw.unlink()
    print(f"-> {final} ({final.stat().st_size // 1_000_000} MB, {i / fps + 28:.0f} s)")


if __name__ == "__main__":
    sys.exit(main())
