"""The experiment's exams: fixed roles, four categories, students dealt like cards, 120 s.

  python sim/experiment.py --seeds 201 202     # print the exams (roles, seats, times)

Every exam has the same cast; only WHO plays a role and WHEN changes (both drawn from the seed):

  cheaters (targets)                                       innocent students (lookalikes)
  phone_once    phone in the lap, once (12-20 s)           calculator  on / off / on / off / on (4-8 s each)
  phone_repeat  phone in the lap 3x (6-10 s, breaks 6-10 s) hands_lap  hands in the lap, no phone (6-10 s)
  head_repeat   looks at a neighbour's desk 2x (5-9 s,     single_look looks at a neighbour's desk once (3.5-6 s)
                break 8-15 s)                              clock       looks at the wall clock (3-6 s)
  paper_pass    passes a sheet to a side neighbour         glance      short head turn < 2 s
                (2.5-5 s; the pair counts as one)          handover    hands the sheet to the invigilator
Everyone else writes. One incident = one cheating student (all rounds of a repeated behaviour).

Categories (5 test exams each; seeds 201-205 easy, 206-210 lookalikes, 211-215 hard, 216-220 mixed;
tuning seeds 1-4 = one exam per category):
  easy        cheaters in rows 1-2, normal light, nobody walking
  lookalikes  cheaters anywhere, every innocent role twice
  hard        cheaters in rows 4-5, lights dimmed, the invigilator walks down an aisle
  mixed       cheaters anywhere, dimmed lights, invigilator walk, a bag blocking an aisle
Seats are dealt like cards: per category the allowed seats are shuffled once and handed out exam by exam
(then reshuffled), so every seat gets a turn and no seat is a cheater twice in a row. At most two
cheaters are active at the same time; each student does one thing at a time.
Ground truth: one row per round; the note says "inc=<n> <role> <k>/<rounds>" (lookalikes: "innocent").

Version 3 (generator "experiment3", 2026-11-16), changes grounded in the literature review
(docs/external_evidence.md):
  * 180 s exams;
  * a fifth cheater, peek_repeat: three short looks at a neighbour's desk (1-2.5 s, 3-8 s apart), the way peeking
    is counted in Ahmad & Refik (2022) and measured in Mubin et al. (2020);
  * every student makes everyday movements at random (about one every 50 s, 1-10 s each): stretching, fixing
    clothes, touching the face, scratching the head, resting the head on a hand, shifting posture, arranging
    papers, looking around - the false-positive sources named by Cheatomaly, Keerthana et al. and Haider et al.
    Ground truth "lookalike_fidget" (an alert on one is a false alert);
  * separate seat decks ("-v3").
"""

import argparse
import math
import random

import hall_layout as H
from scenario import INVIG_SPEED, InvigilatorMove, Scenario, ScriptedEvent, _aisle_route, _invig_path

DURATION_S = 120.0
TEST_SEEDS = tuple(range(201, 221))
TUNING_SEEDS = (1, 2, 3, 4)
CATEGORIES = ("easy", "lookalikes", "hard", "mixed")
CHEATERS = ("phone_once", "phone_repeat", "head_repeat", "paper_pass")
INNOCENTS = ("calculator", "hands_lap", "single_look", "clock", "glance", "handover")
MAX_ACTIVE_CHEATERS = 2
T0, T1 = 6.0, DURATION_S - 8.0           # incidents happen between these times
DURATION_V3 = 180.0
CHEATERS_V3 = CHEATERS + ("peek_repeat",)
FIDGET_EVERY_S = 50.0                    # v3: mean time between two everyday movements of one student
FIDGET_S = {"stretch": (2, 4), "fix_clothes": (2, 4), "touch_face": (1.5, 4), "scratch_head": (1.5, 3),
            "head_on_hand": (4, 10), "posture_shift": (2, 5), "arrange_papers": (2, 4), "look_around": (0.8, 2.0)}


def category_of(seed):
    if seed in TUNING_SEEDS:
        return CATEGORIES[seed - 1]
    return CATEGORIES[(seed - TEST_SEEDS[0]) // 5 % 4]


def exam_index(seed):
    """Position of the exam within its category (deals the next seats)."""
    return seed - 1 if seed in TUNING_SEEDS else (seed - TEST_SEEDS[0]) % 5


def cheater_rows(category):
    return {"easy": (1, 2), "hard": (H.ROWS - 1, H.ROWS)}.get(category, tuple(range(1, H.ROWS + 1)))


def deal(category, index, n, pool, salt):
    """The index-th hand of n seats from a deck of `pool`, reshuffled when it runs out (deterministic)."""
    out, deck_no, pos = [], (index * n) // len(pool), (index * n) % len(pool)
    while len(out) < n:
        deck = sorted(pool)
        random.Random(f"{category}-{salt}-{deck_no}").shuffle(deck)
        take = [s for s in deck[pos:] if s not in out][: n - len(out)]
        out += take
        deck_no, pos = deck_no + 1, 0
    return out


class _Plan:
    def __init__(self, rng, t0=T0, t1=T1):
        self.rng, self.t0, self.t1 = rng, t0, t1
        self.busy = {s: [] for s in H.seat_ids()}
        self.cheat = []                                   # (a, b) of cheater incidents

    def free(self, seats, a, b, buf=3.0):
        return all(not (a < e + buf and s < b + buf) for seat in seats for s, e in self.busy[seat])

    def active_cheaters(self, a, b):
        return sum(1 for s, e in self.cheat if a < e and s < b)

    def book(self, seats, a, b, cheater=False):
        for s in seats:
            self.busy[s].append((a, b))
        if cheater:
            self.cheat.append((a, b))

    def place(self, seats, pattern, cheater, tries=400):
        """pattern: [(duration, gap_after)] -> start time of the first round, or None."""
        total = sum(d + g for d, g in pattern) - pattern[-1][1]
        for _ in range(tries):
            a = self.rng.uniform(self.t0, self.t1 - total)
            spans, t = [], a
            for d, g in pattern:
                spans.append((t, t + d))
                t += d + g
            if not all(self.free(seats, s, e) for s, e in spans):
                continue
            if cheater and self.active_cheaters(a, a + total) >= MAX_ACTIVE_CHEATERS:
                continue
            for s, e in spans:
                self.book(seats, s, e)
            if cheater:
                self.cheat.append((a, a + total))
            return spans
        return None


def _rounds(rng, n, dur, gap):
    return [(rng.uniform(*dur), rng.uniform(*gap) if i < n - 1 else 0.0) for i in range(n)]


def _side(rng, seat, taken=()):
    sides = [s for s in ("left", "right") if H.neighbour(seat, s) and H.neighbour(seat, s) not in taken]
    return rng.choice(sides) if sides else None


def generate(seed, version=2, students=None):
    """students: seat only that many (H.occupied_seats); None keeps what H.set_students() chose (default all)."""
    if students is not None:
        H.set_students(students)
    v3 = version >= 3
    dur = DURATION_V3 if v3 else DURATION_S
    t0, t1 = T0, dur - 8.0
    cat = category_of(seed)
    idx = exam_index(seed)
    rng = random.Random(seed * 7919 + (3 if v3 else 0))
    plan = _Plan(rng, t0, t1)
    events, invig, meta = [], [], {"category": cat, "roles": []}
    meta["students"] = H.n_students()
    rows = cheater_rows(cat)
    pool = [s for s in H.seat_ids() if H.parse(s)[0] in rows]
    deck = f"{cat}-{'tune' if seed in TUNING_SEEDS else 'test'}" + ("-v3" if v3 else "")   # separate decks
    if H.n_students() < len(H.all_seat_ids()):
        deck += f"-n{H.n_students()}"                     # fewer students: their own seat decks
    cheaters = CHEATERS_V3 if v3 else CHEATERS
    cheater_seats = deal(deck, idx, len(cheaters), pool, "cheat")
    used = set(cheater_seats)

    def add(role, seat, spans, pose, item, gt_type, inc, partner=None, partner_pose=None, gt_seat=None):
        n = len(spans)
        for k, (a, b) in enumerate(spans, 1):
            note = f"inc={inc} {role} {k}/{n}" if inc else f"innocent {role}"
            events.append(ScriptedEvent(role, seat, round(a, 2), round(b, 2), pose, item, partner, partner_pose,
                                        gt_type, gt_seat or seat, note))

    inc = 0
    for role, seat in zip(cheaters, cheater_seats):
        inc += 1
        if role == "paper_pass":
            side = _side(rng, seat, used - {seat})
            if side is None:
                side = _side(rng, seat)
            if side is None:                               # nobody beside this student (very small exams)
                meta["roles"].append({"inc": inc, "role": role, "seat": seat, "cheater": True})
                continue
            other = H.neighbour(seat, side)
            used.add(other)
            spans = plan.place([seat, other], _rounds(rng, 1, (2.5, 5.0), (0, 0)), True)
            back = "left" if side == "right" else "right"
            if spans:
                add(role, seat, spans, f"pass_{side}", "paper", "material_exchange", inc, other, f"pass_{back}",
                    "+".join(sorted((seat, other))))
            meta["roles"].append({"inc": inc, "role": role, "seat": seat, "partner": other, "cheater": True})
            continue
        if role == "phone_once":
            spans = plan.place([seat], _rounds(rng, 1, (12, 20), (0, 0)), True)
            pose, item, gt = "phone_lap", "phone", "phone_in_hand"
        elif role == "phone_repeat":
            spans = plan.place([seat], _rounds(rng, 3, (6, 10), (6, 10)), True)
            pose, item, gt = "phone_lap", "phone", "phone_in_hand"
        elif role == "peek_repeat":                        # v3: three short looks (Ahmad & Refik 2022)
            side = _side(rng, seat)
            spans = plan.place([seat], _rounds(rng, 3, (1.0, 2.5), (3, 8)), True)
            pose, item, gt = f"head_{side}", None, "head_turned"
        else:                                              # head_repeat
            side = _side(rng, seat)
            spans = plan.place([seat], _rounds(rng, 2, (5, 9), (8, 15)), True)
            pose, item, gt = f"head_{side}", None, "head_turned"
        if spans:
            add(role, seat, spans, pose, item, gt, inc)
        meta["roles"].append({"inc": inc, "role": role, "seat": seat, "cheater": True})

    innocents = [r for r in INNOCENTS for _ in range(2 if cat == "lookalikes" else 1)]
    free_seats = [s for s in H.seat_ids() if s not in used]
    innocents = innocents[:len(free_seats)]               # small exams: as many look-alikes as there are seats
    inno_seats = deal(deck, idx, len(innocents), free_seats, "innocent")
    for role, seat in zip(innocents, inno_seats):
        if role == "calculator":
            spans = plan.place([seat], _rounds(rng, 3, (4, 8), (6, 12)), False)
            args = ("hold_calculator", "calculator", "lookalike_calculator")
        elif role == "hands_lap":
            spans = plan.place([seat], _rounds(rng, 1, (6, 10), (0, 0)), False)
            args = ("hands_lap", None, "lookalike_hands_lap")
        elif role == "single_look":
            spans = plan.place([seat], _rounds(rng, 1, (3.5, 6), (0, 0)), False)
            args = (f"head_{_side(rng, seat)}", None, "lookalike_single_look")
        elif role == "clock":
            spans = plan.place([seat], _rounds(rng, 1, (3, 6), (0, 0)), False)
            args = ("look_clock", None, "lookalike_clock")
        elif role == "glance":
            spans = plan.place([seat], _rounds(rng, 1, (0.8, 1.8), (0, 0)), False)
            args = (f"head_{_side(rng, seat)}", None, "lookalike_glance")
        else:                                              # handover: the invigilator collects the sheet
            r, s = H.parse(seat)
            side = "right" if s == 1 else "left" if s == H.SEATS else rng.choice(("left", "right"))
            gi = s - 1 if side == "right" else s - 2
            route = _aisle_route(H.GAP_Y[gi], H.student_xy(seat)[0] + 0.25)
            walk = sum(math.dist(p, q) for p, q in zip(route, route[1:])) / INVIG_SPEED
            spans = None
            for _ in range(100):
                d = rng.uniform(3, 5)
                a = rng.uniform(t0 + walk, t1 - walk - d)
                if plan.free([seat], a, a + d) and all(a + d + walk + 2 < m.start or a - walk - 2 > m.end for m in invig):
                    plan.book([seat], a, a + d)
                    invig.append(InvigilatorMove(a - walk, a + d + walk, "handover",
                                                 _invig_path(route, a - walk) + _invig_path(route[::-1], a + d), seat))
                    spans = [(a, a + d)]
                    break
            if spans:
                add(role, seat, spans, f"pass_{side}", "paper", "lookalike_authorised_exchange", 0,
                    gt_seat=f"{seat}+INV")
            meta["roles"].append({"role": role, "seat": seat, "cheater": False})
            continue
        if spans:
            add(role, seat, spans, *args, 0)
        meta["roles"].append({"role": role, "seat": seat, "cheater": False})

    if v3:                                                 # everyday movements of every student
        kinds = H.FIDGETS
        for seat in H.seat_ids():
            frng = random.Random(f"{seed}-fidget-{seat}")
            a = frng.uniform(0, FIDGET_EVERY_S / 2)
            while a < dur - 3:
                k = frng.choice(kinds)
                d = frng.uniform(*FIDGET_S[k])
                if a + d < dur - 1 and plan.free([seat], a, a + d, buf=1.0):
                    plan.book([seat], a, a + d)
                    pose = f"head_{frng.choice(('left', 'right'))}" if k == "look_around" else k
                    events.append(ScriptedEvent(f"fidget_{k}", seat, round(a, 2), round(a + d, 2), pose, None,
                                                gt_type="lookalike_fidget", gt_seat=seat, note=f"normal {k}"))
                a += d + frng.expovariate(1.0 / FIDGET_EVERY_S)

    lights, blockages = [], []
    if cat in ("hard", "mixed"):
        a = rng.uniform(20, 50)
        lights.append({"start": round(a, 1), "end": round(a + 45, 1), "level": 0.35})
        gy = rng.choice(H.GAP_Y)
        route = _aisle_route(gy, H.desk_xy(f"R{H.ROWS}S1")[0] - 0.4)
        walk = sum(math.dist(p, q) for p, q in zip(route, route[1:])) / INVIG_SPEED
        for _ in range(60):
            a = rng.uniform(15, dur - 2 * walk - 10)
            if all(a + 2 * walk + 6 < m.start or a - 2 > m.end for m in invig):
                invig.append(InvigilatorMove(a, a + 2 * walk + 4, "walk",
                                             _invig_path(route, a) + _invig_path(route[::-1], a + walk + 4)))
                break
    if cat == "mixed":
        gi = rng.randrange(len(H.GAP_Y))
        bx = (H.desk_xy("R2S1")[0] + H.desk_xy("R3S1")[0]) / 2 + rng.choice((0.0, -H.ROW_PITCH))
        blockages.append({"start": round(rng.uniform(10, 40), 1), "end": dur, "x": round(bx, 3),
                          "y": H.GAP_Y[gi], "gap": gi})
    events.sort(key=lambda e: e.start)
    invig.sort(key=lambda m: m.start)
    scn = Scenario(seed, dur, events, invig, lights, blockages)
    scn.meta = meta
    return scn


def fidget_events(dur, busy, seed, seats=None):
    """Everyday movements for every student outside its busy spans (v3; also used by scenario files with
    "everyday_movements": true). busy: {seat: [(start, end, ...)]}."""
    out = []
    for seat in seats or H.seat_ids():
        frng = random.Random(f"{seed}-fidget-{seat}")
        spans = [(b[0], b[1]) for b in busy.get(seat, [])]
        a = frng.uniform(0, FIDGET_EVERY_S / 2)
        while a < dur - 3:
            k = frng.choice(H.FIDGETS)
            d = frng.uniform(*FIDGET_S[k])
            if a + d < dur - 1 and all(not (a < e + 1.0 and s < a + d + 1.0) for s, e in spans):
                spans.append((a, a + d))
                pose = f"head_{frng.choice(('left', 'right'))}" if k == "look_around" else k
                out.append(ScriptedEvent(f"fidget_{k}", seat, round(a, 2), round(a + d, 2), pose, None,
                                         gt_type="lookalike_fidget", gt_seat=seat, note=f"normal {k}"))
            a += d + frng.expovariate(1.0 / FIDGET_EVERY_S)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=list(TEST_SEEDS))
    ap.add_argument("--version", type=int, default=2)
    ap.add_argument("--students", type=int, default=None)
    args = ap.parse_args()
    for seed in args.seeds:
        scn = generate(seed, args.version, args.students)
        print(f"exam {seed} ({scn.meta['category']}):")
        for r in scn.meta["roles"]:
            evs = [e for e in scn.events if e.seat == r["seat"] and e.kind == r["role"]]
            times = ", ".join(f"{e.start:.0f}-{e.end:.0f}" for e in evs) or "NOT PLACED"
            print(f"   {'cheater ' if r['cheater'] else 'innocent'} {r['role']:<13} {r['seat']:<5} {times}")


if __name__ == "__main__":
    main()
