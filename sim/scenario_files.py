"""Editable scenario files (sim/scenarios/*.json): what happens, by whom, when.

Everything else - poses, held objects, the invigilator's path, the ground truth - is derived, so a
scenario is a short list you can write by hand. Example (sim/scenarios/example.json):

  {"name": "example", "duration": 120,
   "events": [
     {"kind": "phone", "seat": "R5S2", "start": 10, "duration": 20},
     {"kind": "head_turn", "seat": "R3S4", "start": 35, "duration": 8, "towards": "left"},
     {"kind": "pass_paper", "seat": "R2S3", "start": 50, "duration": 3, "to": "right"},
     {"kind": "calculator", "seat": "R1S1", "start": 20, "duration": 15}],
   "invigilator_walks": [{"start": 60, "aisle": 2}],
   "dim_lights": [{"start": 80, "duration": 30, "level": 0.35}],
   "blocked_aisles": [{"start": 0, "aisle": 1, "between_rows": [2, 3]}]}

Event kinds (seat = R<row>S<seat>, start / duration in seconds):
  phone               target    phone hidden in the lap (seen only from beside the student) -> phone_in_hand
  phone_visible       target    phone held above the desk               -> phone_in_hand
  head_turn           target    towards "left" | "right" (a neighbour)  -> head_turned
  pass_paper          target    to "left" | "right" neighbour           -> material_exchange (pair)
  calculator          lookalike permitted device in the hand
  hands_lap           lookalike hands in the lap, no phone (the robot has to check)
  calculator_lap      lookalike calculator held in the lap, under the desk (the robot has to check)
  look_clock          lookalike looks at the wall clock
  glance              lookalike head turn shorter than 2 s ("towards")
  single_look         lookalike one look at a neighbour's desk ("towards"); PROCTA alerts only a repeated one
  hand_to_invigilator lookalike the invigilator walks to the seat and takes the sheet
  raise_hand          -         no ground truth
  fidget_<movement>   lookalike everyday movement: stretch, fix_clothes, touch_face, scratch_head, head_on_hand,
                                posture_shift, arrange_papers; v4: adjust_chair, think_up, read_close, rub_eyes,
                                drink, turn_page, lean_back, pen_pause
Realistic students (v4, "realistic_students": true): eased, per-student movement, and these composite actions
(each one ground-truth row over its whole duration; the steps inside are generated, seeded):
  phone_sneaky        target    nervous glances, then head bowed over a phone between the knees (3-7 s), writing,
                                repeated                                -> phone_in_hand
  cheat_sheet         target    glances, then reads a slip under the left hand (1-3 s), writing, repeated -> cheat_sheet
  peek_neighbour      target    short peeks at the neighbour's paper ("towards") between writing -> head_turned
  nervous_looker      lookalike honest but restless: looks around a lot          -> lookalike_looking_around
  borrow_pen          lookalike reaches to the neighbour ("to") for a pen         -> lookalike_borrow (pair)
With "everyday_movements" and "realistic_students" every student also readjusts the chair, looks up to think,
leans in to read, rubs the eyes, drinks, turns the page, ... about every 15 s (experiment.EVERYDAY_V4).
Aisles are the gaps between desk columns, numbered 0.. from the students' left (0 = between S1
and S2). Each seat does one thing at a time; the loader reports every problem at once.
"""

import json
import math
from pathlib import Path

import hall_layout as H
from scenario import (DURATION_S, INVIG_SPEED, InvigilatorMove, Scenario, ScriptedEvent, _aisle_route,
                      _invig_path)

KINDS = {                  # kind -> (pose, held item, ground-truth type)
    "phone": ("phone_lap", "phone", "phone_in_hand"),
    "phone_visible": ("hold_phone", "phone", "phone_in_hand"),
    "head_turn": (None, None, "head_turned"),
    "pass_paper": (None, "paper", "material_exchange"),
    "calculator": ("hold_calculator", "calculator", "lookalike_calculator"),
    "hands_lap": ("hands_lap", None, "lookalike_hands_lap"),
    "calculator_lap": ("phone_lap", "calculator", "lookalike_calculator_lap"),
    "look_clock": ("look_clock", None, "lookalike_clock"),
    "glance": (None, None, "lookalike_glance"),
    "single_look": (None, None, "lookalike_single_look"),
    "hand_to_invigilator": (None, "paper", "lookalike_authorised_exchange"),
    "raise_hand": ("raise_hand", None, ""),
    # everyday movements (experiment v3): normal behaviour; an alert on one is a false alert
    **{f"fidget_{k}": (k, None, "lookalike_fidget") for k in ("stretch", "fix_clothes", "touch_face", "scratch_head",
                                                            "head_on_hand", "posture_shift", "arrange_papers",
                                                            # v4 everyday behaviour (experiment.EVERYDAY_V4)
                                                            "adjust_chair", "think_up", "read_close", "rub_eyes",
                                                            "drink", "turn_page", "lean_back", "pen_pause")},
    # v4 composite actions (expanded into steps by _steps)
    "phone_sneaky": ("writing", None, "phone_in_hand"),
    "cheat_sheet": ("writing", None, "cheat_sheet"),
    "peek_neighbour": ("writing", None, "head_turned"),
    "nervous_looker": ("writing", None, "lookalike_looking_around"),
    "borrow_pen": (None, "pen", "lookalike_borrow"),
}
_FROM_GENERATOR = {"phone_once": "phone", "phone_repeat": "phone", "head_repeat": "head_turn",
                   "paper_pass": "pass_paper", "single_look": "single_look", "clock": "look_clock",
                   "handover": "hand_to_invigilator", "phone_in_hand": "phone", "head_turned": "head_turn", "material_exchange": "pass_paper",
                   "calculator": "calculator", "clock": "look_clock", "glance": "glance",
                   "handover": "hand_to_invigilator", "fidget_look_around": "glance"}


COMPOSITE = ("phone_sneaky", "cheat_sheet", "peek_neighbour", "nervous_looker")


def _steps(kind, a, b, side, rng):
    """A realistic behaviour as timed steps [(start, end, pose, item)] inside [a, b]; writing in between."""
    out, t = [], a + 0.05

    def add(d, pose, item=None):
        nonlocal t
        e = min(t + d, b - 0.05)
        if e - t > 0.3:
            out.append((round(t, 2), round(e, 2), pose, item))
        t = e

    def glances(n):
        nonlocal t
        for _ in range(n):
            add(rng.uniform(0.5, 1.2), rng.choice(H.GLANCES))
            t += rng.uniform(0.3, 0.9)

    while t < b - 1.0:
        if kind == "phone_sneaky":
            glances(rng.choice((1, 2, 2, 3)))
            add(rng.uniform(3.0, 7.0), "phone_lap_down", "phone")
            t += rng.uniform(2.0, 5.0)
        elif kind == "cheat_sheet":
            glances(rng.choice((0, 1, 1, 2)))
            add(rng.uniform(1.2, 3.0), "sheet_peek", "note")
            t += rng.uniform(1.5, 4.0)
        elif kind == "peek_neighbour":
            if rng.random() < 0.5:
                glances(1)
            add(rng.uniform(1.0, 2.2), f"peek_{side}")
            t += rng.uniform(2.0, 5.0)
        else:                                                # nervous_looker: honest, restless
            add(rng.uniform(0.5, 1.6), rng.choice(H.GLANCES + (f"glance_{side}",)))
            t += rng.uniform(1.5, 6.0)
    return out


def _walk(route):
    return sum(math.dist(p, q) for p, q in zip(route, route[1:])) / INVIG_SPEED


def load(path):
    """Scenario file -> Scenario. Raises ValueError listing every problem."""
    path = Path(path)
    d = json.loads(path.read_text(encoding="utf-8"))
    H.set_students(d.get("students"))                # "students": n seats only n of the desks (H.occupied_seats)
    seats = set(H.seat_ids())
    events, invig, problems, busy = [], [], [], {}

    def occupy(seat, a, b, what):
        if seat not in seats:
            if seat in H.all_seat_ids():
                problems.append(f"{what}: {seat} is an empty desk with {H.n_students()} students")
            else:
                problems.append(f"{what}: unknown seat {seat} (R1S1..R{H.ROWS}S{H.SEATS})")
            return False
        for a0, b0, w0 in busy.get(seat, []):
            if a < b0 and a0 < b:
                problems.append(f"{what}: {seat} is already busy with {w0} at {max(a, a0):.1f} s")
        busy.setdefault(seat, []).append((a, b, what))
        return True

    for i, e in enumerate(d.get("events", [])):
        kind, seat = e.get("kind"), e.get("seat")
        what = f"event {i} ({kind} {seat})"
        if kind not in KINDS:
            problems.append(f"{what}: unknown kind (use {', '.join(KINDS)})")
            continue
        try:
            a = float(e["start"])
            b = a + float(e.get("duration", 5.0))
        except (KeyError, ValueError):
            problems.append(f"{what}: needs a numeric start (and duration)")
            continue
        pose, item, gt = KINDS[kind]
        side = e.get("towards", e.get("to", "right"))
        if side not in ("left", "right"):
            problems.append(f"{what}: towards / to must be 'left' or 'right'")
            continue
        partner = partner_pose = None
        gt_seat, note = seat, e.get("note", kind.replace("_", " "))
        if kind in ("head_turn", "glance", "single_look"):
            pose = f"head_{side}"
        if kind == "pass_paper":
            partner = H.neighbour(seat, side) if seat in seats else None
            if partner is None:
                problems.append(f"{what}: no neighbour on the {side}")
                continue
            pose, partner_pose = f"pass_{side}", ("pass_left" if side == "right" else "pass_right")
            gt_seat = "+".join(sorted((seat, partner)))
            occupy(partner, a, b, what)
        if kind == "hand_to_invigilator" and seat in seats:
            sn = H.parse(seat)[1]
            side = "right" if sn == 1 else "left" if sn == H.SEATS else side
            gap = H.GAP_Y[sn - 1 if side == "right" else sn - 2]
            route = _aisle_route(gap, H.student_xy(seat)[0] + 0.25)
            w = _walk(route)
            invig.append(InvigilatorMove(a - w, b + w, "handover", _invig_path(route, a - w) + _invig_path(route[::-1], b), seat))
            pose, gt_seat = f"pass_{side}", f"{seat}+INV"
        if kind == "borrow_pen":
            partner = H.neighbour(seat, side) if seat in seats else None
            if partner is None:
                problems.append(f"{what}: no neighbour on the {side}")
                continue
            pose, partner_pose = f"pass_{side}", ("pass_left" if side == "right" else "pass_right")
            gt_seat = "+".join(sorted((seat, partner)))
            occupy(partner, a, b, what)
        if kind in COMPOSITE and occupy(seat, a, b, what):
            import random
            rng = random.Random(f"{d.get('name', path.stem)}-{seat}-{a}")
            events.append(ScriptedEvent(kind, seat, a, b, "writing", None, None, None, gt, gt_seat, note))
            for s0, s1, p, it in _steps(kind, a, b, side, rng):
                events.append(ScriptedEvent(kind, seat, s0, s1, p, it, gt_type="", gt_seat=gt_seat,
                                            note=f"step: {p}"))
            continue
        if kind == "glance" and b - a >= 2.0:
            problems.append(f"{what}: a glance must be shorter than 2 s (use head_turn)")
        if occupy(seat, a, b, what):
            events.append(ScriptedEvent(kind, seat, a, b, pose, item, partner, partner_pose, gt, gt_seat, note))
    for w in d.get("invigilator_walks", []):
        gi = int(w.get("aisle", len(H.GAP_Y) // 2))
        if not 0 <= gi < len(H.GAP_Y):
            problems.append(f"invigilator walk: aisle {gi} does not exist (0..{len(H.GAP_Y) - 1})")
            continue
        route = _aisle_route(H.GAP_Y[gi], H.desk_xy(f"R{H.ROWS}S1")[0] - 0.4)
        a, wt = float(w["start"]), _walk(route)
        invig.append(InvigilatorMove(a, a + 2 * wt + 4, "walk", _invig_path(route, a) + _invig_path(route[::-1], a + wt + 4)))
    invig.sort(key=lambda m: m.start)
    for m0, m1 in zip(invig, invig[1:]):
        if m1.start < m0.end:
            problems.append(f"invigilator: the moves at {m0.start:.0f} s and {m1.start:.0f} s overlap")
    duration = float(d.get("duration", DURATION_S))
    lights = [{"start": float(L["start"]), "end": float(L["start"]) + float(L.get("duration", 30)),
               "level": float(L.get("level", 0.35))} for L in d.get("dim_lights", [])]
    blocks = []
    for bl in d.get("blocked_aisles", []):
        gi = int(bl["aisle"])
        r0, r1 = bl.get("between_rows", [2, 3])
        if not (0 <= gi < len(H.GAP_Y) and 1 <= r0 < r1 <= H.ROWS):
            problems.append(f"blocked aisle {bl}: aisle 0..{len(H.GAP_Y) - 1}, rows 1..{H.ROWS}")
            continue
        bx = (H.desk_xy(f"R{r0}S1")[0] + H.desk_xy(f"R{r1}S1")[0]) / 2
        blocks.append({"start": float(bl.get("start", 0.0)), "end": float(bl.get("end", duration)),
                       "x": round(bx, 3), "y": H.GAP_Y[gi], "gap": gi})
    for e in events:
        if e.end > duration:
            problems.append(f"{e.kind} {e.seat}: ends at {e.end:.0f} s, after the scenario ({duration:.0f} s)")
    if problems:
        raise ValueError(f"{path.name}:\n  " + "\n  ".join(problems))
    if d.get("everyday_movements"):                  # v3: every student also stretches, touches the face, ...
        from experiment import everyday_events_v4, fidget_events
        partners = {e.partner: [(e.start, e.end)] for e in events if e.partner}
        taken = {s: [(a, b) for a, b, _ in v] + partners.get(s, []) for s, v in busy.items()}
        for s, v in partners.items():
            taken.setdefault(s, v)
        make = everyday_events_v4 if d.get("realistic_students") else fidget_events   # v4: about every 15 s
        events += make(duration, taken, d.get("name", path.stem))
    events.sort(key=lambda e: e.start)
    scn = Scenario(d.get("name", path.stem), duration, events, invig, lights, blocks)
    scn.meta = {"everyday_movements": bool(d.get("everyday_movements")), "students": H.n_students(),
                "human_motion": bool(d.get("realistic_students"))}
    return scn


def save(scn, path):
    """Scenario (e.g. a generated one) -> editable file, as a starting point."""
    evs = []
    for e in scn.events:
        kind = _FROM_GENERATOR.get(e.kind, e.kind)
        x = {"kind": kind, "seat": e.seat, "start": round(e.start, 1), "duration": round(e.end - e.start, 1)}
        if kind in ("head_turn", "glance", "single_look"):
            x["towards"] = e.pose.split("_")[1]
        if kind == "pass_paper":
            x["to"] = e.pose.split("_")[1]
        evs.append(x)
    walks = []
    for m in scn.invigilator:
        if m.kind == "walk" and len(m.path) > 2:
            y = m.path[2][1]
            walks.append({"start": round(m.start, 1), "aisle": min(range(len(H.GAP_Y)), key=lambda i: abs(H.GAP_Y[i] - y))})
    rows_x = [H.desk_xy(f"R{r}S1")[0] for r in range(1, H.ROWS + 1)]

    def rows_around(x):
        return next(([r, r + 1] for r in range(1, H.ROWS) if rows_x[r] <= x <= rows_x[r - 1]), [1, 2])

    d = {"name": str(scn.seed), "duration": scn.duration, "events": evs, "invigilator_walks": walks,
         "dim_lights": [{"start": L["start"], "duration": round(L["end"] - L["start"], 1), "level": L["level"]}
                        for L in scn.lights],
         "blocked_aisles": [{"start": b["start"], "aisle": b["gap"], "between_rows": rows_around(b["x"])}
                            for b in scn.blockages]}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
    return Path(path)
