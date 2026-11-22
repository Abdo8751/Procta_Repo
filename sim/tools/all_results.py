"""Every result of the project with the same metrics: python sim/tools/all_results.py -> results/all_results.json / .md

Definitions (simulation experiments, scored like summarize_exp.py):
  recall          cheating students caught (at least one correct alert) / cheating students
  precision       correct alerts / all alerts (an alert is correct when type and student match a cheating round)
  F1              2 x precision x recall / (precision + recall)
  accuracy        per student: a student is "flagged" with at least one alert. Correct = a caught cheater or an honest
                  student never flagged. (correct) / students. The student a paper is passed to is left out (neither
                  cheating alone nor innocent).
  alerts / hour, false alerts / hour   over the total exam time of the run
  caught within view  of the cheaters the robot actually saw while they cheated (their seat detected in the robot's
                  camera for >= 1 s during a cheating round; logged per frame since v4, signals.jsonl.gz), the share
                  caught. Runs before v4 did not log the robot's view: not available.
  caught once detected  of the cheaters whose cheating the robot's detector reported at least once while they cheated
                  (the detections PROCTA receives: signals.tsv / signals.jsonl.gz, every run), the share caught
  delay           median time from the start of a cheater's first round to the first correct alert
  alerts per caught cheater   correct alerts / caught cheaters (1 = one reviewable alert per cheating student)
  innocents flagged   honest look-alike students with at least one alert / honest look-alike students
  false alerts per student-hour   false alerts / (students x exam hours): the review load one student causes
Real video and the rule-only simulation use the measures of their own evaluation (named per row).
"""

import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "sim"), str(ROOT / "sim" / "tools"), str(ROOT)]
import summarize_exp as SE  # noqa: E402

NAMES = {"frame": "Frame-level (basic detector)", "ahmad": "Ahmad & Refik rule", "temporal": "Temporal only",
         "procta": "PROCTA"}


VIEW_MIN_S = 1.0


def view_seconds(run, rounds):
    """rounds: [(key, seats, start, end)] -> {key: seconds the robot's camera saw one of the seats during the round}.
    None if the run did not log the robot's view."""
    import gzip
    path = Path(run) / "signals.jsonl.gz"
    if not path.exists():
        return None
    out = {k: 0.0 for k, _, _, _ in rounds}
    prev = None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if prev is not None:
                dt = min(d["t"] - prev[0], 0.25)
                for k, seats, a, b in rounds:
                    if a <= prev[0] <= b and seats & prev[1]:
                        out[k] += dt
            prev = (d["t"], set(d["present"]))
    return out


def detected_frames(run, rounds):
    """rounds: [(key, seats, start, end, types)] -> {key: frames in which the robot's detector reported one of `types`
    for one of the seats during the round (+1 s)}. Reads signals.jsonl.gz (context signals) or signals.tsv."""
    import gzip
    out = {r[0]: 0 for r in rounds}
    run = Path(run)
    if (run / "signals.jsonl.gz").exists():
        def frames():
            with gzip.open(run / "signals.jsonl.gz", "rt", encoding="utf-8") as f:
                for line in f:
                    d = json.loads(line)
                    yield d["t"], [(s, e) for s, e, _ in d["ctx"]]
    elif (run / "signals.tsv").exists():
        def frames():
            for line in (run / "signals.tsv").read_text(encoding="utf-8").splitlines():
                t, _, rest = line.partition("\t")
                yield float(t), [tuple(k.split("|")[:2]) for k in rest.split()]
    else:
        return None
    for t, sigs in frames():
        for k, seats, a, b, types in rounds:
            if a <= t <= b + 1.0 and any(e in types and SE.seats_of(sd) & seats for sd, e in sigs):
                out[k] += 1
    return out


def robot_stats(runs):
    ms = [json.loads((d / "robot_metrics.json").read_text(encoding="utf-8")) for d in runs]
    reo = [r for m in ms for r in m.get("reobservations", [])]
    return {"walked_m_per_exam": sum(m.get("distance_walked_m", 0) for m in ms) / max(1, len(ms)),
            "checks_per_exam": len(reo) / max(1, len(ms)),
            "checks_confirmed": sum(r.get("outcome") == "confirmed" for r in reo),
            "checks": len(reo), "looks_per_exam": sum(m.get("looks", 0) for m in ms) / max(1, len(ms))}


def f1(p, r):
    return 2 * p * r / (p + r) if p + r else 0.0


def sim_run(rel, title, note):
    base = ROOT / rel
    runs = [d for d in sorted(base.glob("s*")) if d.name[1:].isdigit() and (d / "robot_metrics.json").exists()]
    rules = SE.RULES_V3 if any((d / "alerts_ahmad.csv").exists() for d in runs) else ("frame", "temporal", "procta")
    SE.RULES = rules
    tot = {r: {"cheaters": 0, "caught": 0, "alerts": 0, "true": 0, "false": 0, "correct": 0, "students": 0,
               "seen": 0, "caught_seen": 0, "detected": 0, "caught_detected": 0, "student_hours": 0.0} for r in rules}
    seconds, has_view, has_det, scored = 0.0, True, True, []
    role_tot = {}
    for d in runs:
        seed, gt, meta, alerts, _ = SE.load_run(d)
        sc = SE.score_run(seed, gt, meta, alerts)
        scored.append((seed, meta.get("category", ""), sc))
        for ro in meta.get("roles", []):
            if not ro.get("cheater"):
                role_tot[ro["role"]] = role_tot.get(ro["role"], 0) + 1
        typed = [(int(g["note"].split("inc=")[1].split()[0]), SE.seats_of(g["seat"]), float(g["start_s"]), float(g["end_s"]),
                  SE.ACCEPT.get(g["event_type"], {g["event_type"]}))
                 for g in gt if g["event_type"] in SE.TARGETS and "inc=" in g["note"]]
        det = detected_frames(d, typed)
        if det is None:
            has_det = False
        det_inc = {k for k, v in det.items() if v > 0} if det is not None else set()
        rounds = [(int(g["note"].split("inc=")[1].split()[0]), SE.seats_of(g["seat"]), float(g["start_s"]), float(g["end_s"]))
                  for g in gt if g["event_type"] in SE.TARGETS and "inc=" in g["note"]]
        view = view_seconds(d, rounds)
        if view is None:
            has_view = False
        seen_inc = {k for k, v in view.items() if v >= VIEW_MIN_S} if view is not None else set()   # all rounds
        seconds += meta["duration"]
        SE.E.H.set_students(meta.get("students"))
        n = len(SE.E.H.seat_ids())
        partners = {r.get("partner") for r in meta.get("roles", []) if r.get("partner")}
        cheat_seats = {r["seat"] for r in meta.get("roles", []) if r.get("cheater")}
        for r in rules:
            s = sc[r]
            caught = sum(i["caught"] for i in s["incidents"])
            honest = n - len(cheat_seats) - len(partners - cheat_seats)
            flagged = (set(s["innocents_flagged"]) | set(s["bystanders_flagged"])) - cheat_seats - partners
            t = tot[r]
            t["cheaters"] += len(s["incidents"])
            t["caught"] += caught
            t["alerts"] += s["alerts"]
            t["true"] += s["true"]
            t["false"] += s["false"]
            t["correct"] += caught + honest - len(flagged)
            t["students"] += len(s["incidents"]) + honest
            t["seen"] += sum(1 for i in s["incidents"] if i["inc"] in seen_inc)
            t["caught_seen"] += sum(1 for i in s["incidents"] if i["inc"] in seen_inc and i["caught"])
            t["detected"] += sum(1 for i in s["incidents"] if i["inc"] in det_inc)
            t["caught_detected"] += sum(1 for i in s["incidents"] if i["inc"] in det_inc and i["caught"])
            t["student_hours"] += (len(s["incidents"]) + honest) * meta["duration"] / 3600
    hours = seconds / 3600
    agg = SE.aggregate(scored)
    rows = []
    for r in rules:
        t = tot[r]
        a = agg[r]
        p = t["true"] / t["alerts"] if t["alerts"] else 0.0
        rc = t["caught"] / t["cheaters"]
        rows.append({"rule": NAMES[r], "key": r, "caught": t["caught"], "cheaters": t["cheaters"], "recall": rc,
                     "precision": p, "f1": f1(p, rc), "accuracy": t["correct"] / t["students"],
                     "alerts_per_hour": t["alerts"] / hours, "false_per_hour": t["false"] / hours,
                     "alerts": t["alerts"], "false": t["false"],
                     "seen": t["seen"] if has_view else None, "caught_seen": t["caught_seen"] if has_view else None,
                     "detected": t["detected"] if has_det else None,
                     "caught_detected": t["caught_detected"] if has_det else None,
                     "delay_s": None if a["median_delay_s"] != a["median_delay_s"] else a["median_delay_s"],
                     "alerts_per_caught": t["true"] / t["caught"] if t["caught"] else None,
                     "innocents_flagged": a["innocents_flagged"], "innocents": a["innocents"],
                     "false_per_student_hour": t["false"] / t["student_hours"],
                     "per_role": a["per_role"], "innocent_roles_flagged": a["innocent_roles_flagged"],
                     "innocent_roles_total": role_tot})
    t = tot[rules[0]]                                  # reference: a rule that never alerts (accuracy = honest share)
    rows.append({"rule": "Reference: never alert", "key": "none", "caught": 0, "cheaters": t["cheaters"], "recall": 0.0,
                 "precision": None, "f1": 0.0, "accuracy": (t["students"] - t["cheaters"]) / t["students"],
                 "alerts_per_hour": 0.0, "false_per_hour": 0.0, "alerts": 0, "false": 0})
    return {"title": title, "note": note, "exams": len(runs), "hours": hours, "source": rel, "rows": rows,
            "robot": robot_stats(runs), "candidates": agg.get("_candidates")}


def demo_run():
    """The demo exam of the video (one scenario file), scored like the video (compose_demo.py)."""
    import compose_demo as C
    d = ROOT / "results/sim_video_v4"
    out = []
    for key, sub in (("frame", "frame_level"), ("procta", "")):
        gt, extra = C.load_run(d / sub if sub else d)
        inc = C.incidents(gt)
        caught = sum(1 for rows in inc.values() if any(g["alert"] for g in rows))
        view = view_seconds(d, [(k, set(g["seats"]), g["start"], g["end"]) for k, rows in inc.items() for g in rows])
        seen = {k for k, v in view.items() if v >= VIEW_MIN_S}
        caught_seen = sum(1 for k, rows in inc.items() if k in seen and any(g["alert"] for g in rows))
        det = detected_frames(d, [(k, set(g["seats"]), g["start"], g["end"], SE.ACCEPT.get(g["event_type"], {g["event_type"]}))
                                  for k, rows in inc.items() for g in rows])
        dset = {k for k, v in det.items() if v > 0}
        caught_det = sum(1 for k, rows in inc.items() if k in dset and any(g["alert"] for g in rows))
        true_alerts = sum(1 for g in gt if g["target"] and g["alert"]) + sum(len(g.get("repeats", [])) for g in gt)
        false = sum(1 for g in gt if not g["target"] and g["alert"]) + len(extra)
        alerts = true_alerts + false
        cheat = {s for rows in inc.values() for g in rows for s in g["seats"]}
        flagged = ({s for g in gt if not g["target"] and g["alert"] for s in g["seats"]}
                   | {s for a in extra for s in a["seats"]}) - cheat
        hours = 240 / 3600
        p, rc = (true_alerts / alerts if alerts else 0.0), caught / len(inc)
        honest = 30 - len(cheat)
        out.append({"rule": NAMES[key], "key": key, "caught": caught, "cheaters": len(inc), "recall": rc, "precision": p,
                    "f1": f1(p, rc), "accuracy": (caught + honest - len(flagged)) / 30,
                    "alerts_per_hour": alerts / hours, "false_per_hour": false / hours, "alerts": alerts, "false": false,
                    "seen": len(seen), "caught_seen": caught_seen, "detected": len(dset), "caught_detected": caught_det})
    return {"title": "Demo exam (the video)", "note": "1 exam of 240 s, 30 students, 5 cheaters, 9 look-alikes",
            "exams": 1, "hours": 240 / 3600, "source": "results/sim_video_v4", "rows": out}


def replay_phone05():
    """The 20 v4 test exams replayed with the 0.5 s phone hold (PROCTA only)."""
    import pipeline as P
    import tune_v4 as T
    SE.RULES = SE.RULES_V3
    base = ROOT / "results/sim_exp4"
    tot = {"cheaters": 0, "caught": 0, "alerts": 0, "true": 0, "false": 0, "correct": 0, "students": 0}
    seconds = 0.0
    tmp = base / "_replay.csv"
    for d in sorted(base.glob("s2*")):
        seed, gt, meta, alerts, _ = SE.load_run(d)
        rep = T.replay(d, P.LOOKING_DOWN_S, tmp, P.LOOKING_DOWN_REPEAT, phone_s=P.PHONE_S_V4)
        s = SE.score_run(seed, gt, {**meta, "candidates": None}, {r: rep for r in SE.RULES})["procta"]
        seconds += meta["duration"]
        cheat = {r["seat"] for r in meta["roles"] if r.get("cheater")}
        partners = {r.get("partner") for r in meta["roles"] if r.get("partner")} - cheat
        honest = 30 - len(cheat) - len(partners)
        flagged = (set(s["innocents_flagged"]) | set(s["bystanders_flagged"])) - cheat - partners
        caught = sum(i["caught"] for i in s["incidents"])
        rounds = [(int(g["note"].split("inc=")[1].split()[0]), SE.seats_of(g["seat"]), float(g["start_s"]), float(g["end_s"]))
                  for g in gt if g["event_type"] in SE.TARGETS and "inc=" in g["note"]]
        seen = {k for k, v in view_seconds(d, rounds).items() if v >= VIEW_MIN_S}
        typed = [(int(g["note"].split("inc=")[1].split()[0]), SE.seats_of(g["seat"]), float(g["start_s"]), float(g["end_s"]),
                  SE.ACCEPT.get(g["event_type"], {g["event_type"]}))
                 for g in gt if g["event_type"] in SE.TARGETS and "inc=" in g["note"]]
        det = {k for k, v in detected_frames(d, typed).items() if v > 0}
        tot["detected"] = tot.get("detected", 0) + sum(1 for i in s["incidents"] if i["inc"] in det)
        tot["caught_detected"] = tot.get("caught_detected", 0) + sum(1 for i in s["incidents"] if i["inc"] in det and i["caught"])
        tot["seen"] = tot.get("seen", 0) + sum(1 for i in s["incidents"] if i["inc"] in seen)
        tot["caught_seen"] = tot.get("caught_seen", 0) + sum(1 for i in s["incidents"] if i["inc"] in seen and i["caught"])
        tot["cheaters"] += len(s["incidents"])
        tot["caught"] += caught
        tot["alerts"] += s["alerts"]
        tot["true"] += s["true"]
        tot["false"] += s["false"]
        tot["correct"] += caught + honest - len(flagged)
        tot["students"] += len(s["incidents"]) + honest
    tmp.unlink(missing_ok=True)
    hours = seconds / 3600
    p, rc = tot["true"] / tot["alerts"], tot["caught"] / tot["cheaters"]
    row = {"rule": "PROCTA, phone flagged after 0.5 s (replay)", "key": "procta", "caught": tot["caught"],
           "cheaters": tot["cheaters"], "recall": rc, "precision": p, "f1": f1(p, rc),
           "accuracy": tot["correct"] / tot["students"], "alerts_per_hour": tot["alerts"] / hours,
           "false_per_hour": tot["false"] / hours, "alerts": tot["alerts"], "false": tot["false"],
           "seen": tot["seen"], "caught_seen": tot["caught_seen"],
           "detected": tot["detected"], "caught_detected": tot["caught_detected"]}
    return {"title": "Main experiment v4, current phone setting (0.5 s), by replay",
            "note": "the same 20 test exams; logged camera frames replayed through PROCTA", "exams": 20, "hours": hours,
            "source": "results/sim_exp4 (signals.jsonl.gz)", "rows": [row]}


def robot_conditions():
    """Phase 5 (3 Nov): conditions A / B / C on test seeds 101-105 (results/sim_eval/summary.md). Headline numbers as
    reported there (procta/evaluation.py); the detection measure is computed from each run's signals.tsv."""
    hours = 5 * 240 / 3600
    rows = []
    for name, alerts, true, false, caught_n in (("A frame-level, robot at the front", 490, 257, 233, 42),
                                                ("B PROCTA temporal, robot at the front", 15, 9, 6, 9),
                                                ("C PROCTA temporal, robot walks to check", 20, 16, 4, 16)):
        det_n = cd_n = 0
        for seed in range(101, 106):
            d = ROOT / f"results/sim_eval/{name[0]}_s{seed}"
            gt = [g for g in csv.DictReader(open(d / f"gt_{seed}.csv", encoding="utf-8"))
                  if g["event_type"] in ("phone_in_hand", "head_turned", "material_exchange")]
            al = list(csv.DictReader(open(d / "alerts.csv", encoding="utf-8")))
            rounds = [(i, SE.seats_of(g["seat"]), float(g["start_s"]), float(g["end_s"]), {g["event_type"]}) for i, g in enumerate(gt)]
            det = detected_frames(d, rounds) or {}
            for i, g in enumerate(gt):
                hit = any(a["event_type"] == g["event_type"] and SE.same_seat(a["track_id"], g["seat"])
                          and float(g["start_s"]) <= float(a["t_alert"]) <= float(g["end_s"]) + SE.TOL_S for a in al)
                if det.get(i, 0) > 0:
                    det_n += 1
                    cd_n += hit
        p, rc = true / alerts, caught_n / 50
        rows.append({"rule": name, "key": name[0], "caught": caught_n, "cheaters": 50, "recall": rc, "precision": p,
                     "f1": f1(p, rc), "accuracy": None, "alerts_per_hour": alerts / hours, "false_per_hour": false / hours,
                     "alerts": alerts, "false": false, "detected": det_n, "caught_detected": cd_n})
    return {"title": "Robot conditions (3 Nov)", "note": "5 exams of 240 s; 50 cheating events (recall per event)",
            "exams": 5, "hours": hours, "source": "results/sim_eval", "rows": rows}


def hussein():
    h = json.loads((ROOT / "results/eval/hussein/results.json").read_text(encoding="utf-8"))["hussein_test"]
    cm = json.loads((ROOT / "results/eval/hussein/confusion.json").read_text(encoding="utf-8"))
    correct = {"phone": "phone", "exchange": "exchange", "looking": "head turn", "cheat sheet": "no alert", "normal": "no alert"}
    rows = []
    for key, cmk, name in (("B0 frame-level", "test/frame", "Frame-level (basic detector)"),
                           ("temporal, robot-experiment settings", "test/improved_exp", "Temporal rule (robot settings)")):
        r = h[key]
        m = cm[cmk]
        tot = sum(v for v in m.values())
        ok = sum(v for k, v in m.items() if correct.get(k.split("|")[0]) == k.split("|")[1])
        rows.append({"rule": name, "caught": r["detected"], "cheaters": r["events"], "recall": r["recall"],
                     "precision": r["precision"], "f1": f1(r["precision"], r["recall"]), "accuracy": ok / tot,
                     "alerts_per_hour": r["alerts"] / r["hours"], "false_per_hour": r["false"] / r["hours"],
                     "alerts": r["alerts"], "false": r["false"],
                     "seen": r["events"], "caught_seen": r["detected"]})     # fixed camera: every student in view
    return {"title": "Real classroom: Hussein et al. (2022)", "note": "18 test clips (2.9 min); accuracy per student and clip",
            "hours": h["B0 frame-level"]["hours"], "source": "results/eval/hussein", "rows": rows}


def funnel(rel):
    """Where every cheater ended up with PROCTA: caught / detected but not confirmed (and why) / in view but the cheating
    not detected / not in the robot's view; overall and per behaviour."""
    SE.RULES = SE.RULES_V3
    out = {"total": 0, "caught": 0, "detected_not_confirmed": 0, "in_view_not_detected": 0, "not_in_view": 0,
           "seen": 0, "detected": 0, "why": {}, "roles": {}}
    for d in sorted((ROOT / rel).glob("s2*")):
        seed, gt, meta, alerts, _ = SE.load_run(d)
        sc = SE.score_run(seed, gt, meta, alerts)["procta"]
        tg = [g for g in gt if g["event_type"] in SE.TARGETS and "inc=" in g["note"]]
        rounds = [(int(g["note"].split("inc=")[1].split()[0]), SE.seats_of(g["seat"]), float(g["start_s"]), float(g["end_s"])) for g in tg]
        typed = [r + (SE.ACCEPT.get(g["event_type"], {g["event_type"]}),) for r, g in zip(rounds, tg)]
        view, det = view_seconds(d, rounds), detected_frames(d, typed)
        cands = list(csv.DictReader(open(d / "candidates.csv", encoding="utf-8")))
        for i in sc["incidents"]:
            k = i["inc"]
            seen, dt = view.get(k, 0) >= VIEW_MIN_S, det.get(k, 0) > 0
            st = "caught" if i["caught"] else "detected_not_confirmed" if dt else "in_view_not_detected" if seen else "not_in_view"
            out[st] += 1
            out["total"] += 1
            out["seen"] += seen
            out["detected"] += dt
            ro = out["roles"].setdefault(i["role"], {"total": 0, "caught": 0, "detected_not_confirmed": 0,
                                                     "in_view_not_detected": 0, "not_in_view": 0})
            ro["total"] += 1
            ro[st] += 1
            if st == "detected_not_confirmed":
                rr = [r for r in rounds if r[0] == k]
                outs = [c["outcome"] for c in cands if SE.seats_of(c["seat"]) & rr[0][1]
                        and any(a - 1 <= float(c["t_start"]) <= b + 1 for _, _, a, b in rr)]
                order = ["too_short", "context", "weak", "not_repeated", "alert"]       # ties: fixed order
                w = sorted(set(outs), key=lambda o: (-outs.count(o), order.index(o) if o in order else 9))[0] if outs else "unknown"
                out["why"][w] = out["why"].get(w, 0) + 1
    return out


def main():
    sims = [sim_run("results/sim_exp4", "Main experiment v4: realistic students", "20 test exams of 240 s, 30 students, 100 cheaters, 360 look-alikes (phone hold 1.5 s)"),
            replay_phone05(), demo_run(),
            sim_run("results/sim_exp4_tune", "v4 tuning exams", "4 exams of 240 s, run with the first-guess head-down setting (2 s, repeat); used to choose settings, not for testing"),
            sim_run("results/sim_exp3", "Experiment v3", "20 exams of 180 s, 30 students, everyday movements, 100 cheaters"),
            sim_run("results/sim_exp3_n15", "Experiment v3, 15 students", "the v3 exams with half the class"),
            sim_run("results/sim_exp_v2", "Experiment v2 (open desks)", "20 exams of 120 s, 80 cheaters"),
            sim_run("results/sim_exp", "Experiment v1", "20 exams of 120 s, 80 cheaters"),
            robot_conditions()]
    real = [hussein()]
    v5 = None
    if any((ROOT / "results/sim_exp5").glob("s*/robot_metrics.json")):
        v5 = sim_run("results/sim_exp5", "Experiment v5: a much busier exam",
                     "20 test exams of 240 s, 30 students: 8 cheaters and 21 look-alikes each (most repeat their behaviour), "
                     "an everyday movement about every 10 s; settings frozen from v4 (phone 0.5 s, head down 3 s)")
    funnels = {"v4": funnel("results/sim_exp4")}
    if v5:
        funnels["v5"] = funnel("results/sim_exp5")
    out = {"simulation": sims, "real": real, "v5": v5, "funnel": funnels,
           "mendeley": {"frame_precision": 1.00, "frame_recall": 0.90, "frame_accuracy": 0.96, "frames": 15048,
                        "clips": {"frame": {"tp": 24, "fn": 0, "fp": 0, "tn": 36}, "temporal": {"tp": 19, "fn": 5, "fp": 0, "tn": 36}}},
           "test1": {"minutes": 271 / 60, "alerts": {"Frame-level (basic detector)": 908, "B1 3-second rule": 63, "PROCTA": 26}},
           "noise": [{"missed": m, "rule": r, "precision": p, "recall": rc, "false_per_min": fm}
                     for m, r, p, rc, fm in ((0.10, "Frame-level", 0.82, 1.00, 1.41), (0.10, "B1 3-second rule", 0.95, 0.94, 0.12),
                                             (0.10, "PROCTA temporal", 0.92, 0.98, 0.12), (0.30, "Frame-level", 0.90, 1.00, 1.73),
                                             (0.30, "B1 3-second rule", 0.80, 0.42, 0.14), (0.30, "PROCTA temporal", 0.91, 0.97, 0.15))]}
    (ROOT / "results/all_results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    L = ["# All results, same metrics", ""]
    for g in ([v5] if v5 else []) + sims + real:
        L += [f"## {g['title']} ({g['source']})", "", g["note"], "",
              "| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |", "|---|---|---|---|---|---|---|---|---|"]
        for r in g["rows"]:
            acc = "-" if r["accuracy"] is None else f"{r['accuracy']:.3f}"
            prec = "-" if r["precision"] is None else f"{r['precision']:.3f}"
            pov = "-" if r.get("seen") is None else f"{r['caught_seen']}/{r['seen']} ({r['caught_seen'] / r['seen']:.3f})"
            L.append(f"| {r['rule']} | {r['caught']}/{r['cheaters']} | {r['recall']:.3f} | {pov} | {prec} | {r['f1']:.3f} | {acc} | "
                     f"{r['alerts_per_hour']:,.1f} | {r['false_per_hour']:,.1f} |")
        L += ["", "| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | "
                  "false alerts per student-hour |", "|---|---|---|---|---|---|"]
        for r in g["rows"]:
            if r.get("key") == "none":
                continue
            cd = "-" if r.get("detected") is None else f"{r['caught_detected']}/{r['detected']}"
            dl = "-" if r.get("delay_s") is None else f"{r['delay_s']:.1f}"
            ap = "-" if r.get("alerts_per_caught") is None else f"{r['alerts_per_caught']:.2f}"
            inn = "-" if r.get("innocents") is None else f"{r['innocents_flagged']}/{r['innocents']}"
            fs = "-" if r.get("false_per_student_hour") is None else f"{r['false_per_student_hour']:.3f}"
            L.append(f"| {r['rule']} | {cd} | {dl} | {ap} | {inn} | {fs} |")
        if g.get("robot"):
            rb = g["robot"]
            L += ["", f"Robot: walked {rb['walked_m_per_exam']:.0f} m per exam, {rb['checks_per_exam']:.1f} checks beside a "
                      f"student per exam ({rb['checks_confirmed']} of {rb['checks']} confirmed), {rb['looks_per_exam']:.1f} looks per exam."]
        L.append("")
    (ROOT / "results/all_results.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
