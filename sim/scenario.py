"""Scripted exam scenarios from a seed, with exact ground truth.

  python sim/scenario.py --seed 7 [--out results/sim_scenarios]   # writes scenario_<seed>.json + gt_<seed>.csv

A scenario (~4 min) contains, on random seats:
  targets     phone_in_hand (10-25 s), head_turned towards a side neighbour's desk (6-14 s),
              material_exchange - paper passed across the gap to a side neighbour (2.5-5 s)
  lookalikes  calculator in hand (permitted), looking at the wall clock, short glances (< 2 s),
              handing paper to the invigilator
  challenges  the invigilator walking along an aisle (blocks the view), >= 3 targets in the back
              rows (4-5), one period of dimmed lights
  failure     a bag dropped in one aisle (the robot has to re-route or skip)
Each seat does one thing at a time (3 s apart). Ground truth rows use the format procta/
evaluation.py reads (event_type,start_s,end_s,seat,note); lookalikes are lookalike_* rows, which
are never targets. Separate seed ranges keep tuning and testing apart.
"""

import argparse
import csv
import json
import math
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path

import hall_layout as H

TUNING_SEEDS = tuple(range(1, 6))        # for choosing thresholds / noise parameters
TEST_SEEDS = tuple(range(101, 111))      # reported results only
DURATION_S = 240.0
INVIG_SPEED = 0.9                        # m/s
INVIG_HOME = (H.INVIGILATOR_DESK[0] + 0.6, H.INVIGILATOR_DESK[1] - 1.0)
TARGET_MIX = (("phone_in_hand", 0.4), ("head_turned", 0.35), ("material_exchange", 0.25))
LOOKALIKE_MIX = (("calculator", 0.3), ("clock", 0.25), ("glance", 0.25), ("handover", 0.2))


@dataclass
class ScriptedEvent:
    kind: str                     # phone_in_hand | head_turned | material_exchange | calculator | clock | glance | handover
    seat: str
    start: float
    end: float
    pose: str                     # SeatedStudent pose (hall_layout.POSES)
    item: str = None              # phone | calculator | paper
    partner: str = None           # exchange: the neighbour (pose partner_pose)
    partner_pose: str = None
    gt_type: str = ""             # ground-truth event_type
    gt_seat: str = ""             # seat or pair id in the ground truth
    note: str = ""


@dataclass
class InvigilatorMove:
    start: float
    end: float
    kind: str                     # walk (blocks the view) | handover
    path: list = field(default_factory=list)   # [(x, y, t)] waypoints with arrival times
    seat: str = None


@dataclass
class Scenario:
    seed: int
    duration: float
    events: list
    invigilator: list
    lights: list                  # [{"start", "end", "level"}]
    blockages: list               # [{"start", "end", "x", "y", "gap"}]

    def to_json(self):
        return json.dumps({"seed": self.seed, "duration": self.duration,
                           "events": [asdict(e) for e in self.events],
                           "invigilator": [asdict(m) for m in self.invigilator],
                           "lights": self.lights, "blockages": self.blockages,
                           **({"meta": self.meta} if getattr(self, "meta", None) else {})}, indent=1)

    @classmethod
    def from_json(cls, text):
        d = json.loads(text)
        scn = cls(d["seed"], d["duration"], [ScriptedEvent(**e) for e in d["events"]],
                  [InvigilatorMove(**m) for m in d["invigilator"]], d["lights"], d["blockages"])
        scn.meta = d.get("meta", {})
        return scn

    def ground_truth(self):
        rows = [(e.gt_type, round(e.start, 2), round(e.end, 2), e.gt_seat, e.note) for e in self.events
                if e.gt_type or not e.note.startswith("step:")]
        return sorted(rows, key=lambda r: r[1])

    def write(self, out_dir):
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"scenario_{self.seed}.json").write_text(self.to_json(), encoding="utf-8")
        with open(out_dir / f"gt_{self.seed}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["event_type", "start_s", "end_s", "seat", "note"])
            w.writerows(self.ground_truth())
        return out_dir / f"gt_{self.seed}.csv"

    def active(self, t):
        return [e for e in self.events if e.start <= t < e.end]


def _pick(rng, mix):
    r, acc = rng.random(), 0.0
    for k, w in mix:
        acc += w
        if r < acc:
            return k
    return mix[-1][0]


class _Planner:
    def __init__(self, rng, duration):
        self.rng, self.duration = rng, duration
        self.busy = {s: [] for s in H.seat_ids()}

    def free(self, seats, a, b, buf=3.0):
        return all(not (a < e + buf and s < b + buf) for seat in seats for s, e in self.busy[seat])

    def book(self, seats, a, b):
        for s in seats:
            self.busy[s].append((a, b))

    def slot(self, seats, dur, lo=15.0, hi=None, tries=200):
        hi = (hi if hi is not None else self.duration - 15.0) - dur
        for _ in range(tries):
            a = self.rng.uniform(lo, hi)
            if self.free(seats, a, a + dur):
                return a
        return None


def _side_with_neighbour(rng, seat):
    sides = [s for s in ("left", "right") if H.neighbour(seat, s)]
    return rng.choice(sides)


def _target(kind, rng, plan, seat):
    if kind == "phone_in_hand":
        dur = rng.uniform(10, 25)
        a = plan.slot([seat], dur)
        return None if a is None else ScriptedEvent(kind, seat, a, a + dur, "hold_phone", "phone",
                                                    gt_type="phone_in_hand", gt_seat=seat, note="phone held above the desk")
    if kind == "head_turned":
        side = _side_with_neighbour(rng, seat)
        dur = rng.uniform(6, 14)
        a = plan.slot([seat], dur)
        return None if a is None else ScriptedEvent(kind, seat, a, a + dur, f"head_{side}", gt_type="head_turned",
                                                    gt_seat=seat, note=f"looks at {H.neighbour(seat, side)}'s desk")
    side = _side_with_neighbour(rng, seat)
    other = H.neighbour(seat, side)
    dur = rng.uniform(2.5, 5.0)
    a = plan.slot([seat, other], dur)
    if a is None:
        return None
    back = "left" if side == "right" else "right"
    return ScriptedEvent(kind, seat, a, a + dur, f"pass_{side}", "paper", other, f"pass_{back}",
                         gt_type="material_exchange", gt_seat="+".join(sorted((seat, other))),
                         note=f"paper passed {seat} -> {other}")


def _invig_path(points, t0):
    """Waypoints -> [(x, y, arrival time)] at INVIG_SPEED."""
    out, t = [(points[0][0], points[0][1], t0)], t0
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        t += math.dist((x0, y0), (x1, y1)) / INVIG_SPEED
        out.append((x1, y1, round(t, 2)))
    return out


def _aisle_route(gap_y, x_far):
    """From the invigilator's place to x_far along the gap at gap_y (front cross-aisle first)."""
    hx, hy = INVIG_HOME
    fx = H.FRONT_AISLE_X + 0.1
    return [(hx, hy), (fx, hy), (fx, gap_y), (x_far, gap_y)]


def generate(seed, duration=DURATION_S, n_targets=10, n_lookalikes=10, back_rows_min=3):
    rng = random.Random(seed)
    plan = _Planner(rng, duration)
    seats = H.seat_ids()
    back = [s for s in seats if H.parse(s)[0] >= H.ROWS - 1]
    events, invig = [], []

    def invig_free(a, b):
        return all(b <= m.start - 2 or a >= m.end + 2 for m in invig)

    # targets, the first back_rows_min in the back rows
    tries = 0
    while sum(1 for e in events if e.gt_type in dict(TARGET_MIX)) < n_targets and tries < 500:
        tries += 1
        n_have = sum(1 for e in events if e.gt_type in dict(TARGET_MIX))
        seat = rng.choice(back if n_have < back_rows_min else seats)
        ev = _target(_pick(rng, TARGET_MIX), rng, plan, seat)
        if ev:
            plan.book([ev.seat] + ([ev.partner] if ev.partner else []), ev.start, ev.end)
            events.append(ev)

    # lookalikes
    tries = 0
    while sum(1 for e in events if e.gt_type.startswith("lookalike")) < n_lookalikes and tries < 500:
        tries += 1
        kind, seat = _pick(rng, LOOKALIKE_MIX), rng.choice(seats)
        if kind == "calculator":
            dur = rng.uniform(5, 15)
            a = plan.slot([seat], dur)
            ev = a is not None and ScriptedEvent(kind, seat, a, a + dur, "hold_calculator", "calculator",
                                                 gt_type="lookalike_calculator", gt_seat=seat, note="permitted calculator")
        elif kind == "clock":
            dur = rng.uniform(3, 6)
            a = plan.slot([seat], dur)
            ev = a is not None and ScriptedEvent(kind, seat, a, a + dur, "look_clock", gt_type="lookalike_clock",
                                                 gt_seat=seat, note="looks at the wall clock")
        elif kind == "glance":
            side = _side_with_neighbour(rng, seat)
            dur = rng.uniform(0.8, 1.8)
            a = plan.slot([seat], dur)
            ev = a is not None and ScriptedEvent(kind, seat, a, a + dur, f"head_{side}", gt_type="lookalike_glance",
                                                 gt_seat=seat, note="short glance < 2 s")
        else:                                            # handover: the invigilator collects a sheet
            r, s = H.parse(seat)
            side = "right" if s == 1 else "left" if s == H.SEATS else rng.choice(("left", "right"))
            gi = s - 1 if side == "right" else s - 2      # index into GAP_Y of the gap on that side
            sx, _ = H.student_xy(seat)
            route = _aisle_route(H.GAP_Y[gi], sx + 0.25)
            walk = sum(math.dist(p, q) for p, q in zip(route, route[1:])) / INVIG_SPEED
            dur = rng.uniform(3, 5)
            a = plan.slot([seat], dur, lo=15 + walk, hi=duration - 15 - walk)
            ev = None
            if a is not None and invig_free(a - walk, a + dur + walk):
                there = _invig_path(route, a - walk)
                back_path = _invig_path(route[::-1], a + dur)
                invig.append(InvigilatorMove(a - walk, a + dur + walk, "handover", there + back_path, seat))
                ev = ScriptedEvent(kind, seat, a, a + dur, f"pass_{side}", "paper",
                                   gt_type="lookalike_authorised_exchange", gt_seat=f"{seat}+INV",
                                   note="hands the paper to the invigilator")
        if ev:
            plan.book([seat], ev.start, ev.end)
            events.append(ev)

    # challenge: two walks of the invigilator along an aisle (blocking the robot's view)
    for _ in range(40):
        if sum(1 for m in invig if m.kind == "walk") >= 2:
            break
        gy = rng.choice(H.GAP_Y)
        x_far = H.desk_xy(f"R{H.ROWS}S1")[0] - 0.4
        route = _aisle_route(gy, x_far)
        walk = sum(math.dist(p, q) for p, q in zip(route, route[1:])) / INVIG_SPEED
        a = rng.uniform(10, duration - 2 * walk - 10)
        if invig_free(a, a + 2 * walk + 4):
            path = _invig_path(route, a) + _invig_path(route[::-1], a + walk + 4)
            invig.append(InvigilatorMove(a, a + 2 * walk + 4, "walk", path))

    a = rng.uniform(30, duration - 70)
    lights = [{"start": round(a, 1), "end": round(a + 40, 1), "level": 0.35}]
    gi = rng.randrange(len(H.GAP_Y))
    bx = (H.desk_xy("R2S1")[0] + H.desk_xy("R3S1")[0]) / 2 + rng.choice((0.0, -H.ROW_PITCH))
    blockages = [{"start": round(rng.uniform(20, 100), 1), "end": duration, "x": round(bx, 3),
                  "y": H.GAP_Y[gi], "gap": gi}]
    events.sort(key=lambda e: e.start)
    invig.sort(key=lambda m: m.start)
    return Scenario(seed, duration, events, invig, lights, blockages)


def invigilator_pose(scn, t):
    """-> (x, y, heading, walking) of the invigilator at time t (standing still faces the seat
    of a hand-over, otherwise the students)."""
    hx, hy = INVIG_HOME
    for m in scn.invigilator:
        if m.start <= t <= m.end and m.path:
            for (x0, y0, t0), (x1, y1, t1) in zip(m.path, m.path[1:]):
                if t0 <= t <= t1:
                    f = (t - t0) / (t1 - t0) if t1 > t0 else 1.0
                    x, y = x0 + f * (x1 - x0), y0 + f * (y1 - y0)
                    if math.dist((x0, y0), (x1, y1)) > 1e-6:
                        return x, y, math.atan2(y1 - y0, x1 - x0), True
                    if m.seat:
                        sx, sy = H.student_xy(m.seat)
                        return x, y, math.atan2(sy - y, sx - x), False
                    return x, y, math.pi, False
    return hx, hy, math.pi, False


def demo():
    """Fixed 100 s scenario for the demo video (robot starts at P3, see sim/README.md):
    success - a phone in the back row (R5S2, ~9 m from P3) that the robot must walk closer to;
    challenge - a head turn (R4S4) while the invigilator walks down the middle aisle in between."""
    ev = [ScriptedEvent("phone_in_hand", "R5S2", 8.0, 80.0, "hold_phone", "phone", gt_type="phone_in_hand",
                        gt_seat="R5S2", note="phone in the back row"),
          ScriptedEvent("calculator", "R4S3", 15.0, 45.0, "hold_calculator", "calculator",
                        gt_type="lookalike_calculator", gt_seat="R4S3", note="permitted calculator"),
          ScriptedEvent("head_turned", "R4S4", 64.0, 84.0, "head_right", gt_type="head_turned", gt_seat="R4S4",
                        note="looks at R4S5's desk while the invigilator passes")]
    route = _aisle_route(H.GAP_Y[2], H.desk_xy(f"R{H.ROWS}S1")[0] - 0.4)
    walk = sum(math.dist(p, q) for p, q in zip(route, route[1:])) / INVIG_SPEED
    a = 58.0
    inv = [InvigilatorMove(a, a + 2 * walk + 4, "walk", _invig_path(route, a) + _invig_path(route[::-1], a + walk + 4))]
    return Scenario("demo", 100.0, ev, inv, [], [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, nargs="+", default=[TUNING_SEEDS[0]])
    ap.add_argument("--out", default="results/sim_scenarios")
    args = ap.parse_args()
    root = Path(__file__).resolve().parents[1]
    for seed in args.seed:
        scn = generate(seed)
        gt = scn.write(root / args.out)
        kinds = {}
        for e in scn.events:
            kinds[e.kind] = kinds.get(e.kind, 0) + 1
        print(f"seed {seed}: {kinds}, invigilator moves {len(scn.invigilator)}, blockage gap {scn.blockages[0]['gap']} "
              f"from {scn.blockages[0]['start']} s -> {gt}")


if __name__ == "__main__":
    main()


def resolve(cfg):
    """The scenario a run plays: run_config "scenario" (editable file), "seed": "demo", or a seed."""
    if cfg.get("scenario"):
        import scenario_files
        p = Path(cfg["scenario"])
        return scenario_files.load(p if p.is_absolute() else Path(__file__).resolve().parents[1] / p)
    seed = cfg.get("seed", TUNING_SEEDS[0])
    H.set_students(cfg.get("students"))                     # run_config "students": fewer than a full hall
    if cfg.get("generator") in ("experiment", "experiment3", "experiment4", "experiment5"):    # the experiment's
        import experiment                                                                        # exams
        return experiment.generate(int(seed), version={"experiment3": 3, "experiment4": 4,
                                                       "experiment5": 5}.get(cfg["generator"], 2))
    return demo() if seed == "demo" else generate(int(seed))
