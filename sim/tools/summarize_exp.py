"""Score the experiment: every rule against the same ground truth, overall and per category.

  python sim/tools/summarize_exp.py                      # results/sim_exp -> summary.md, summary.json
  python sim/tools/summarize_exp.py --dir results/sim_exp_tune

Matching (same rule as procta/evaluation.py): an alert is TRUE when its event type and seat (pairs
order-free) match a cheating round and it fires between the round's start and 1 s after its end;
every other alert is FALSE. An INCIDENT is one cheating student (all rounds of a repeated behaviour):
it is CAUGHT when at least one of its rounds has a true alert.

Metrics per rule
  caught              incidents caught / incidents (95 % Wilson interval)
  false alerts / exam false alerts per 120 s exam
  alerts / incident   true alerts per caught incident (1 = one reviewable alert per cheating student)
  innocents flagged   innocent students (lookalike roles) with at least one alert / innocent students
  bystanders flagged  other students (only writing) with at least one alert, per exam
  precision           true alerts / all alerts
  delay               first true alert - start of the incident's first round (s)
  chance hit          control for "caught": share of 20 s windows in which an honest student who only writes
                      gets a phone alert anyway - how often a rule would "catch" a phone by chance
  false alerts / min  false alerts per minute of exam (whole hall) - comparable across exam lengths (v4)

Experiment v4 also scores "what PROCTA saw" (<run>/candidates.csv, sim/pipeline.py CandidateLog): every run of
raw detections of one student and behaviour is a candidate; PROCTA either picked it up (alert) or dismissed it
(context / not repeated / too short / weak). Each candidate is matched to what the student was really doing
(cheating round, look-alike role, everyday movement, or nothing scripted).
"""

import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sim"))
import experiment as E  # noqa: E402

RULES = ("frame", "temporal", "procta")
NAMES = {"frame": "Frame-level (baseline)", "temporal": "Temporal only", "procta": "PROCTA (temporal + context)",
         "ahmad": "Ahmad & Refik peek rule"}
RULES_V3 = ("frame", "ahmad", "temporal", "procta")
TARGETS = ("phone_in_hand", "head_turned", "material_exchange", "cheat_sheet")
# alert types that count as catching a cheating round (v4: a phone between the knees is seen as a bowed head;
# a cheat sheet as a bowed / turned head - "suspicious, check it")
ACCEPT = {"phone_in_hand": {"phone_in_hand", "looking_down"}, "head_turned": {"head_turned"},
          "material_exchange": {"material_exchange"}, "cheat_sheet": {"looking_down", "head_turned", "phone_in_hand"}}
TOL_S = 1.0


def seats_of(ident):
    return {p for p in str(ident).split("+") if p and p != "INV"}


def same_seat(a, b):
    return set(str(a).split("+")) == set(str(b).split("+"))


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def load_run(d):
    seed = int(d.name[1:])
    gt = list(csv.DictReader(open(d / f"gt_{seed}.csv", encoding="utf-8")))
    meta = json.loads((d / f"scenario_{seed}.json").read_text(encoding="utf-8")).get("meta", {})
    alerts = {r: list(csv.DictReader(open(d / f"alerts_{r}.csv", encoding="utf-8"))) for r in RULES}
    robot = json.loads((d / "robot_metrics.json").read_text(encoding="utf-8"))
    dur = json.loads((d / f"scenario_{seed}.json").read_text(encoding="utf-8")).get("duration", E.DURATION_S)
    meta = {**meta, "duration": dur}
    cp = d / "candidates.csv"
    meta["candidates"] = list(csv.DictReader(open(cp, encoding="utf-8"))) if cp.exists() else None
    return seed, gt, meta, alerts, robot


def what_was_it(gt_rows, roles, seats, a, b):
    """What the student(s) were really doing during [a, b] -> (group, label): group cheating / lookalike /
    everyday / nothing."""
    best = None
    for g in gt_rows:
        if not (seats & seats_of(g["seat"])) or not (g["start"] - 1.0 <= b and a <= g["end"] + TOL_S):
            continue
        if g["event_type"] in TARGETS and "inc=" in g["note"]:
            return "cheating", g["note"].split()[1]
        if g["event_type"] == "lookalike_fidget":
            best = best or ("everyday", g["note"].split()[-1])
        elif g["event_type"].startswith("lookalike_"):
            best = ("lookalike", g["note"].replace("innocent ", "").split()[0] if g["note"].startswith("innocent")
                    else g["event_type"][9:])
    return best or ("nothing", "only writing")


def score_candidates(gt, meta):
    cands = meta.get("candidates")
    if cands is None:
        return None
    rows = [{**g, "start": float(g["start_s"]), "end": float(g["end_s"])} for g in gt]
    out = {"n": len(cands), "outcome": Counter(), "by_group": defaultdict(Counter), "by_label": defaultdict(Counter),
           "by_event": defaultdict(Counter)}
    for c in cands:
        grp, lab = what_was_it(rows, meta.get("roles", []), seats_of(c["seat"]), float(c["t_start"]), float(c["t_end"]))
        o = c["outcome"]
        out["outcome"][o] += 1
        out["by_group"][grp][o] += 1
        out["by_label"][f"{grp}: {lab}"][o] += 1
        out["by_event"][c["event"]][o] += 1
    return {k: (dict(v) if isinstance(v, Counter) else {kk: dict(vv) for kk, vv in v.items()} if isinstance(v, dict) else v)
            for k, v in out.items()}


def score_run(seed, gt, meta, alerts):
    rounds = []
    for g in gt:
        if g["event_type"] in TARGETS and "inc=" in g["note"]:
            inc = int(g["note"].split("inc=")[1].split()[0])
            rounds.append({**g, "inc": inc, "start": float(g["start_s"]), "end": float(g["end_s"])})
    roles = meta.get("roles", [])
    incidents = {r["inc"]: r for r in roles if r.get("cheater")}
    innocent_seats = {r["seat"]: r["role"] for r in roles if not r.get("cheater")}
    role_seats = {r["seat"] for r in roles} | {r.get("partner") for r in roles if r.get("partner")}
    fidgets = [{**g, "start": float(g["start_s"]), "end": float(g["end_s"])} for g in gt
               if g["event_type"] == "lookalike_fidget"]
    dur = meta.get("duration", E.DURATION_S)
    out = {}
    for rule in RULES:
        true_by_inc, false, first = defaultdict(int), [], {}
        for a in alerts[rule]:
            t = float(a["t_alert"])
            hit = next((r for r in rounds if a["event_type"] in ACCEPT.get(r["event_type"], {r["event_type"]})
                        and same_seat(r["seat"], a["track_id"])
                        and r["start"] <= t <= r["end"] + TOL_S), None)
            if hit:
                true_by_inc[hit["inc"]] += 1
                first.setdefault(hit["inc"], t)
            else:
                false.append(a)
        flagged_inno = {s for a in false for s in seats_of(a["track_id"]) if s in innocent_seats}
        flagged_by = {s for a in false for s in seats_of(a["track_id"]) if s not in role_seats}
        causes = Counter()
        for a in false:
            ss = seats_of(a["track_id"])
            inn = [innocent_seats[s] for s in ss if s in innocent_seats]
            t = float(a["t_alert"])
            fid = next((f for f in fidgets if f["seat"] in ss and f["start"] - 1 <= t <= f["end"] + TOL_S), None)
            causes["innocent " + inn[0] if inn else "normal movement: " + fid["note"].split()[-1] if fid
                   else "cheater, wrong type/time" if ss & role_seats else "bystander"] += 1
        inc_rows = []
        for inc, r in incidents.items():
            rr = [x for x in rounds if x["inc"] == inc]
            t0 = min((x["start"] for x in rr), default=float("nan"))
            inc_rows.append({"inc": inc, "role": r["role"], "seat": r["seat"], "rounds": len(rr),
                             "caught": inc in first, "alerts": true_by_inc.get(inc, 0),
                             "delay": round(first[inc] - t0, 2) if inc in first else None})
        # control: 20 s windows on students who only write; does the rule raise a phone alert there anyway?
        win, hits = 0, 0
        E.H.set_students(meta.get("students"))
        for seat in E.H.seat_ids():
            if seat in role_seats:
                continue
            ts = [float(a["t_alert"]) for a in alerts[rule] if a["event_type"] == "phone_in_hand" and seat in seats_of(a["track_id"])]
            for k in range(int(dur // 20)):
                win += 1
                hits += any(20 * k <= t < 20 * k + 20 for t in ts)
        out[rule] = {"chance_windows": win, "chance_hits": hits, "alerts": len(alerts[rule]), "true": sum(true_by_inc.values()), "false": len(false),
                     "incidents": inc_rows, "innocents": len(innocent_seats),
                     "innocents_flagged": sorted(flagged_inno),
                     "innocent_roles_flagged": [innocent_seats[s] for s in sorted(flagged_inno)],
                     "bystanders_flagged": sorted(flagged_by), "false_causes": dict(causes), "minutes": dur / 60.0}
    out["_candidates"] = score_candidates(gt, meta)
    return out


def aggregate(runs):
    """runs: [(seed, category, scores)] -> per rule totals."""
    agg = {}
    for rule in RULES:
        incs = [i for _, _, sc in runs for i in sc[rule]["incidents"]]
        n_al = sum(sc[rule]["alerts"] for _, _, sc in runs)
        n_true = sum(sc[rule]["true"] for _, _, sc in runs)
        n_false = sum(sc[rule]["false"] for _, _, sc in runs)
        caught = [i for i in incs if i["caught"]]
        n_inno = sum(sc[rule]["innocents"] for _, _, sc in runs)
        n_inno_fl = sum(len(sc[rule]["innocents_flagged"]) for _, _, sc in runs)
        roles = defaultdict(lambda: [0, 0])
        for i in incs:
            roles[i["role"]][1] += 1
            roles[i["role"]][0] += i["caught"]
        inno_roles = Counter(r for _, _, sc in runs for r in sc[rule]["innocent_roles_flagged"])
        causes = Counter()
        for _, _, sc in runs:
            causes.update(sc[rule]["false_causes"])
        delays = [i["delay"] for i in caught if i["delay"] is not None]
        agg[rule] = {
            "exams": len(runs), "incidents": len(incs), "caught": len(caught),
            "caught_rate": len(caught) / len(incs) if incs else float("nan"),
            "caught_ci95": wilson(len(caught), len(incs)),
            "alerts": n_al, "true_alerts": n_true, "false_alerts": n_false,
            "false_per_exam": n_false / len(runs) if runs else float("nan"),
            "false_per_min": n_false / max(1e-9, sum(sc[rule].get("minutes", 2.0) for _, _, sc in runs)),
            "alerts_per_caught_incident": n_true / len(caught) if caught else float("nan"),
            "precision": n_true / n_al if n_al else float("nan"),
            "innocents": n_inno, "innocents_flagged": n_inno_fl,
            "bystanders_flagged_per_exam": sum(len(sc[rule]["bystanders_flagged"]) for _, _, sc in runs) / max(1, len(runs)),
            "median_delay_s": sorted(delays)[len(delays) // 2] if delays else float("nan"),
            "chance_hit_rate": sum(sc[rule]["chance_hits"] for _, _, sc in runs) / max(1, sum(sc[rule]["chance_windows"] for _, _, sc in runs)),
            "per_role": {k: {"caught": v[0], "of": v[1]} for k, v in roles.items()},
            "innocent_roles_flagged": dict(inno_roles), "false_causes": dict(causes)}
    cands = [sc["_candidates"] for _, _, sc in runs if sc.get("_candidates")]
    if cands:
        tot = {"n": 0, "minutes": sum(sc["procta"].get("minutes", 4.0) for _, _, sc in runs if sc.get("_candidates")),
               "outcome": Counter(), "by_group": defaultdict(Counter), "by_label": defaultdict(Counter),
               "by_event": defaultdict(Counter)}
        for c in cands:
            tot["n"] += c["n"]
            tot["outcome"].update(c["outcome"])
            for key in ("by_group", "by_label", "by_event"):
                for k, v in c[key].items():
                    tot[key][k].update(v)
        agg["_candidates"] = {"n": tot["n"], "minutes": tot["minutes"], "outcome": dict(tot["outcome"]),
                              **{k: {kk: dict(vv) for kk, vv in tot[k].items()} for k in ("by_group", "by_label", "by_event")}}
    return agg


def candidates_md(c):
    """'What PROCTA saw' section (v4)."""
    OUTCOMES = ("alert", "context", "not_repeated", "too_short", "weak")          # as sim/pipeline.py
    OUTCOME_NAMES = {"alert": "picked up (alert)", "context": "dismissed: the exam context explains it",
                     "not_repeated": "dismissed: not repeated (single look / head down)",
                     "too_short": "dismissed: too short", "weak": "dismissed: weak / unsteady detection"}
    n, mins = c["n"], c["minutes"]
    oc = c["outcome"]
    L = ["", "## What PROCTA saw: every candidate and its decision", "",
         f"{n} candidates in {mins:.0f} exam minutes ({n / mins:.1f} per minute). A candidate is one run of raw detections "
         "of one student and one behaviour (gaps up to 1 s bridged). PROCTA picked up "
         f"{oc.get('alert', 0)} ({100 * oc.get('alert', 0) / max(1, n):.1f}%) and dismissed the rest:", "",
         "| decision | candidates | share |", "|---|---|---|"]
    for o in OUTCOMES:
        L.append(f"| {OUTCOME_NAMES[o]} | {oc.get(o, 0)} | {100 * oc.get(o, 0) / max(1, n):.1f}% |")
    L += ["", "By what the student was really doing:", "",
          "| student was ... | candidates | picked up | dismissed | picked-up share |", "|---|---|---|---|---|"]
    names = {"cheating": "cheating (target)", "lookalike": "look-alike behaviour (honest)",
             "everyday": "everyday movement (honest)", "nothing": "only writing (honest)"}
    for g in ("cheating", "lookalike", "everyday", "nothing"):
        v = c["by_group"].get(g, {})
        tot = sum(v.values())
        up = v.get("alert", 0)
        L.append(f"| {names[g]} | {tot} | {up} | {tot - up} | {100 * up / max(1, tot):.1f}% |")
    L += ["", "Per behaviour (most candidates first):", "",
          "| behaviour | candidates | picked up | context | not repeated | too short | weak |", "|---|---|---|---|---|---|---|"]
    for lab, v in sorted(c["by_label"].items(), key=lambda kv: -sum(kv[1].values())):
        L.append(f"| {lab} | {sum(v.values())} | " + " | ".join(str(v.get(o, 0)) for o in OUTCOMES) + " |")
    L += ["", "Per detected event type:", "",
          "| event | candidates | picked up | context | not repeated | too short | weak |", "|---|---|---|---|---|---|---|"]
    for ev, v in sorted(c["by_event"].items(), key=lambda kv: -sum(kv[1].values())):
        L.append(f"| {ev} | {sum(v.values())} | " + " | ".join(str(v.get(o, 0)) for o in OUTCOMES) + " |")
    return L


def fmt(x, nd=2):
    return "-" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def markdown(overall, per_cat, robot, seeds, title):
    L = [f"# {title}", "",
         f"Exams: {len(seeds)} (seeds {seeds[0]}-{seeds[-1]}) (cast and exam length: docs/experiment.md) "
         "students per exam. The robot ran each exam ONCE; all three rules scored the same camera frames.", "",
         "## Overall", "",
         "| rule | cheaters caught | 95% CI | false alerts / exam | false alerts / min | alerts per caught cheater | "
         "innocents flagged | bystanders flagged / exam | precision | median delay (s) | chance hit |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in RULES:
        a = overall[r]
        lo, hi = a["caught_ci95"]
        L.append(f"| {NAMES[r]} | {a['caught']}/{a['incidents']} ({100 * a['caught_rate']:.0f}%) | "
                 f"{100 * lo:.0f}-{100 * hi:.0f}% | {a['false_per_exam']:.1f} | {a['false_per_min']:.2f} | "
                 f"{fmt(a['alerts_per_caught_incident'], 1)} | "
                 f"{a['innocents_flagged']}/{a['innocents']} | {a['bystanders_flagged_per_exam']:.1f} | "
                 f"{fmt(a['precision'])} | {fmt(a['median_delay_s'], 1)} | {100 * a['chance_hit_rate']:.0f}% |")
    L += ["", "Chance hit: in this share of 20 s windows an honest student who only writes got a phone alert anyway. "
          "A rule with a high chance hit also 'catches' cheaters by accident, so its caught rate is inflated.", "",
          "## Per category (cheaters caught / false alerts per exam / innocents flagged)", "",
          "| category | " + " | ".join(NAMES[r] for r in RULES) + " |", "|---|" + "---|" * len(RULES)]
    for cat in E.CATEGORIES:
        if cat not in per_cat:
            continue
        cells = []
        for r in RULES:
            a = per_cat[cat][r]
            cells.append(f"{a['caught']}/{a['incidents']} caught, {a['false_per_exam']:.1f} false, "
                         f"{a['innocents_flagged']}/{a['innocents']} innocents")
        L.append(f"| {cat} | " + " | ".join(cells) + " |")
    L += ["", "## Per cheating behaviour (caught / incidents)", "",
          "| behaviour | " + " | ".join(NAMES[r] for r in RULES) + " |", "|---|" + "---|" * len(RULES)]
    for role in (E.CHEATERS_V4 if V4 else E.CHEATERS_V3 if RULES == RULES_V3 else E.CHEATERS):
        L.append(f"| {role} | " + " | ".join(f"{overall[r]['per_role'].get(role, {}).get('caught', 0)}/"
                                            f"{overall[r]['per_role'].get(role, {}).get('of', 0)}" for r in RULES) + " |")
    L += ["", "## Innocent students flagged, by what they did", "",
          "| innocent behaviour | " + " | ".join(NAMES[r] for r in RULES) + " |", "|---|" + "---|" * len(RULES)]
    for role in (sorted(set(E.INNOCENTS_V4 + E.EXTRA_LOOKALIKES_V4)) if V4 else E.INNOCENTS):
        L.append(f"| {role} | " + " | ".join(str(overall[r]["innocent_roles_flagged"].get(role, 0)) for r in RULES) + " |")
    L += ["", "## Where the false alerts come from", "",
          "| cause | " + " | ".join(NAMES[r] for r in RULES) + " |", "|---|" + "---|" * len(RULES)]
    causes = sorted({c for r in RULES for c in overall[r]["false_causes"]})
    for c in causes:
        L.append(f"| {c} | " + " | ".join(str(overall[r]["false_causes"].get(c, 0)) for r in RULES) + " |")
    L += ["", "## Robot (identical for every rule)", "",
          f"* walked {robot['distance_m']:.0f} m per exam on average; {robot['walks']} investigations "
          f"({robot['confirmed']} confirmed, {robot['rejected']} rejected); {robot['looks']} looks from the front",
          f"* blocked aisles met: {robot['blocked']} (re-routed: {robot['rerouted']})"]
    if overall.get("_candidates"):
        L += candidates_md(overall["_candidates"])
    return "\n".join(L) + "\n"


V4 = False


def main():
    global RULES, V4
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/sim_exp")
    args = ap.parse_args()
    base = ROOT / args.dir
    if any(base.glob("s*/alerts_ahmad.csv")):          # experiment v3: the published peek rule as a 4th rule
        RULES = RULES_V3
    V4 = any(base.glob("s*/candidates.csv"))
    runs, robots, per_exam = [], [], []
    for d in sorted(base.glob("s*"), key=lambda p: int(p.name[1:]) if p.name[1:].isdigit() else 0):
        if not (d / "robot_metrics.json").exists() or not d.name[1:].isdigit():
            continue
        seed, gt, meta, alerts, robot = load_run(d)
        sc = score_run(seed, gt, meta, alerts)
        cat = meta.get("category", E.category_of(seed))
        runs.append((seed, cat, sc))
        robots.append(robot)
        per_exam.append({"seed": seed, "category": cat, **{r: {"caught": sum(i["caught"] for i in sc[r]["incidents"]),
                                                              "incidents": len(sc[r]["incidents"]),
                                                              "false": sc[r]["false"], "alerts": sc[r]["alerts"],
                                                              "false_per_min": round(sc[r]["false"] / sc[r]["minutes"], 3)}
                                                          for r in RULES}})
    if not runs:
        sys.exit(f"no finished runs in {base}")
    overall = aggregate(runs)
    per_cat = {c: aggregate([x for x in runs if x[1] == c]) for c in E.CATEGORIES if any(x[1] == c for x in runs)}
    reo = [r for rb in robots for r in rb.get("reobservations", [])]
    robot = {"distance_m": sum(r["distance_walked_m"] for r in robots) / len(robots), "walks": len(reo),
             "confirmed": sum(r.get("outcome") == "confirmed" for r in reo),
             "rejected": sum(str(r.get("outcome", "")).startswith("rejected") for r in reo),
             "looks": sum(r.get("looks", 0) for r in robots),
             "blocked": sum(len(r.get("blocked_aisles", [])) for r in robots),
             "rerouted": sum(r.get("blocked_recoveries", 0) for r in robots)}
    seeds = [s for s, _, _ in runs]
    title = ("Experiment v5 results (a much busier exam)" if "exp5" in args.dir else
             "Experiment v4 results (realistic students)" if V4 else "Experiment results") + \
        ": frame-level vs temporal vs PROCTA" + (" (tuning exams)" if "tune" in args.dir else "")
    (base / "summary.md").write_text(markdown(overall, per_cat, robot, seeds, title), encoding="utf-8")
    detail = {s: sc for s, _, sc in runs}
    (base / "summary.json").write_text(json.dumps({"seeds": seeds, "overall": overall, "per_category": per_cat,
                                                   "robot": robot, "per_exam": per_exam, "detail": detail},
                                                  indent=1, default=list), encoding="utf-8")
    print((base / "summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
