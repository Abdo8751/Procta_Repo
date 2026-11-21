"""Progress report for the supervisor: one self-contained HTML file with every result, the datasets (with images),
what was taken from the studies, the gap, the limits and the direction.

  python scripts/make_report.py        ->  results/report/PROCTA_report.html

Images of the datasets are read from results/report/img/ (extracted once from the datasets) and embedded; the
report shows real people from the public datasets and our own recording, so it stays local (results/ is not in git).
"""

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/report"
IMG = OUT / "img"


def img(name, alt, w=None):
    p = IMG / name
    if not p.exists():
        return ""
    b = base64.b64encode(p.read_bytes()).decode()
    style = f' style="max-width:{w}px"' if w else ""
    return f'<img src="data:image/jpeg;base64,{b}" alt="{alt}"{style}>'


def fig(name, cap, alt=None):
    return f'<figure>{img(name, alt or cap)}<figcaption>{cap}</figcaption></figure>'


def video(src, cap):
    return (f'<figure class="vid"><video src="{src}" controls muted playsinline preload="metadata"></video>'
            f'<figcaption>{cap}</figcaption></figure>')


def say(text):
    return f'<div class="say"><span>Say</span><p>{text}</p></div>'


def table(head, rows, cls="", hl=None, hl_row=None):
    """hl: index of the column to highlight (PROCTA); hl_row: index of the row to highlight."""
    th = "".join(f'<th{" class=hl" if i == hl else ""}>{h}</th>' for i, h in enumerate(head))
    trs = "".join(f'<tr{" class=hl" if j == hl_row else ""}>' + "".join(
        f'<td{" class=hl" if i == hl else ""}>{c}</td>' for i, c in enumerate(r)) + "</tr>" for j, r in enumerate(rows))
    return f'<div class="tw"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>'


def pct(a, b):
    return f"{a}/{b} ({100 * a / b:.0f} %)"


def main():
    s3 = json.loads((ROOT / "results/sim_exp3/summary.json").read_text(encoding="utf-8"))
    o3 = s3["overall"]
    ev = json.loads((ROOT / "results/eval/results.json").read_text(encoding="utf-8"))
    e3 = ev["webots_sim_exp3"]
    e1, e2 = ev["webots_sim_exp"], ev["webots_sim_exp_v2"]
    hus = ev.get("hussein_test") or json.loads((ROOT / "results/eval/hussein/results.json").read_text())["hussein_test"]
    rules = [("frame", "Frame-level (basic detector)"), ("ahmad", "Ahmad &amp; Refik rule (published)"),
             ("temporal", "Temporal only"), ("procta", "<b>PROCTA</b>")]
    ekey = {"frame": "B0 frame-level", "ahmad": "Ahmad & Refik peek rule (published)",
            "temporal": "B1+B3 temporal + consolidation", "procta": "B3 full PROCTA (+ context)"}

    def r3(rule):
        a, e = o3[rule], e3[ekey[rule]]
        return [dict(rules)[rule], pct(a["caught"], a["incidents"]), f'{a["caught_ci95"][0] * 100:.0f}-{a["caught_ci95"][1] * 100:.0f} %',
                f'{a["false_per_exam"]:,.1f}', f'{e["false_per_hour"]:,.0f}', f'{a["innocents_flagged"]}/{a["innocents"]}',
                f'{e["precision"]:.2f}', f'{e["duplicates_per_match"]:.2f}', f'{e["delay_median_s"]:.1f} s']

    sim3 = table(["Rule", "Cheaters caught", "95 % CI", "False alerts / exam", "False alerts / hour",
                  "Innocent look-alike students flagged", "Event precision", "Duplicates per caught event",
                  "Median delay"], [r3(r) for r, _ in rules], "num", hl_row=3)
    roles = [("phone_once", "Phone in the lap, once"), ("phone_repeat", "Phone in the lap, 3 times"),
             ("head_repeat", "Head turn, 2 times (5-9 s)"), ("peek_repeat", "Short peeks, 3 times (1-2.5 s)"),
             ("paper_pass", "Paper pass")]
    per_role = table(["Cheating behaviour (20 each)"] + [n for _, n in rules],
                     [[n] + [f'{o3[r]["per_role"][k]["caught"]}' for r, _ in rules] for k, n in roles], "num", hl=4)
    inno = [("calculator", "Calculator"), ("hands_lap", "Hands in the lap"), ("single_look", "One look at a neighbour"),
            ("clock", "Looking at the clock"), ("glance", "Short glance"), ("handover", "Hand-in to the invigilator")]
    per_inno = table(["Innocent behaviour (25 students each)"] + [n for _, n in rules],
                     [[n] + [str(o3[r]["innocent_roles_flagged"].get(k, 0)) for r, _ in rules] for k, n in inno], "num", hl=4)
    mv = ["arrange_papers", "fix_clothes", "head_on_hand", "look_around", "posture_shift", "scratch_head", "stretch",
          "touch_face"]
    mv_rows = [[k.replace("_", " ")] + [f'{o3[r]["false_causes"].get("normal movement: " + k, 0):,}' for r, _ in rules]
               for k in mv]
    movements = table(["Everyday movement"] + [n for _, n in rules], mv_rows, "num", hl=4)
    earlier = table(["Simulation run", "Rule", "Cheaters caught", "False alerts / hour", "Event precision"], [
        ["v1: 20 exams, 120 s, desks with front panels", "Frame-level", "61/80 (76 %)", f'{e1["B0 frame-level"]["false_per_hour"]:,.0f}', "0.00"],
        ["", "<b>PROCTA</b>", "21/80 (26 %)", f'{e1["B3 full PROCTA (+ context)"]["false_per_hour"]:.1f}', "1.00"],
        ["v2: same exams, open desks", "Frame-level", "61/80 (76 %)", f'{e2["B0 frame-level"]["false_per_hour"]:,.0f}', "0.00"],
        ["", "<b>PROCTA</b>", "19/80 (24 %)", f'{e2["B3 full PROCTA (+ context)"]["false_per_hour"]:.1f}', "0.95"]], "num n2")

    # Hussein (real classroom)
    hb, hp = hus["B0 frame-level"], hus["temporal, robot-experiment settings"]
    hus_t = table(["Rule (test students 5-8, 18 clips)", "Alerts", "Correct", "Duplicates", "False",
                   "False on clips with nothing to flag", "Event precision", "Event recall"], [
        ["Frame-level (basic detector)", hb["alerts"], hb["matched"], hb["duplicates"], hb["false"], "20",
         f'{hb["precision"]:.2f}', f'{hb["recall"]:.2f} ({hb["detected"]}/{hb["events"]})'],
        ["<b>Temporal rule</b> (robot settings)", hp["alerts"], hp["matched"], hp["duplicates"], hp["false"], "<b>0</b>",
         f'<b>{hp["precision"]:.2f}</b>', f'{hp["recall"]:.2f} ({hp["detected"]}/{hp["events"]})']], "num", hl_row=1)
    cm = json.loads((ROOT / "results/eval/hussein/confusion.json").read_text(encoding="utf-8"))
    cols = ["phone", "exchange", "head turn", "no alert"]
    tr = [("phone", "Phone (8)"), ("exchange", "Exchange (4)"), ("looking", "Looking at neighbour (4)"),
          ("cheat sheet", "Cheat sheet (4)"), ("normal", "Normal (16)")]

    def cmat(key):
        m = cm[key]
        return table(["True \\ reported"] + cols, [[lab] + [str(m.get(f"{t}|{c}", 0)) for c in cols] for t, lab in tr],
                     "num cm")
    cm_frame, cm_temp = cmat("test/frame"), cmat("test/improved_exp")
    cm_mend = table(["True \\ reported", "Turned", "Not turned"], [
        ["Head turned sideways (6,357 frames)", "5,739", "618"],
        ["Facing the screen, up or down (8,691)", "0", "8,691"]], "num cm")
    f3, p3 = o3["frame"], o3["procta"]
    cm_sim = table(["True \\ reported", "Frame-level: alert", "Frame-level: none", "PROCTA: alert", "PROCTA: none"], [
        ["Cheater (100)", f3["caught"], 100 - f3["caught"], p3["caught"], 100 - p3["caught"]],
        ["Innocent look-alike (150)", f3["innocents_flagged"], 150 - f3["innocents_flagged"], p3["innocents_flagged"],
         150 - p3["innocents_flagged"]],
        ["Only writing + everyday movements (per exam)", f'{f3["bystanders_flagged_per_exam"]:.1f}', "-",
         f'{p3["bystanders_flagged_per_exam"]:.1f}', "-"]], "num cm")

    studies = table(["Study", "What it gave us", "What we used or changed"], [
        ["Ahmad &amp; Refik 2022 (Nao robot invigilator)", "3 peeks of 1 s before a warning; 12-19 % of students tried to cheat; 3 wrong warnings in 26 sessions",
         "Short-peek cheater added; their rule scored as a published baseline; 13-17 % cheating students kept; per-student head calibration planned"],
        ["Mubin et al. 2020 (passive Nao, 4 students)", "Looking at a neighbour: 0.24 % of the time (~2.6 s); copying &le; 17 %; a static robot can watch only a few students",
         "Peeks made short; walking robot justified; two-annotator labelling adopted for our own recordings"],
        ["Atoum et al. (OEP, online exams)", "5 s time window works best; 12 false alarms / h at 80 % instance recall; human proctors 20-54 / h; cheating instances ~13 s",
         "Temporal confirmation supported; false alerts per hour as the main metric; published reference point"],
        ["Cheatomaly 2026 (real classrooms)", "Phones and under-table material are 64 % of cases; errors from posture changes, handling objects, lighting; context is the open problem",
         "Phone hidden in the lap kept as main case; everyday-movement look-alikes added; dim-light condition kept"],
        ["Keerthana et al. 2026 (online)", "Per-frame YOLOv8n phone + head-angle rule; false positives from reading movements (61 %) and calculators (16 %)",
         "Our frame-level baseline = this published design; calculator and desk-object look-alikes kept"],
        ["Haider et al. 2025 (exam hall)", "YOLOv8n-pose head direction + duration; false positives from yawning, scratching, glancing",
         "Same head-direction approach supported; scratching and face-touching added as movements"],
        ["Systematic reviews (Nigam 2021; Malhotra &amp; Chhabra 2026)", "Human in the loop; 20 % of studies report no standard metrics, 30 % not reproducible",
         "Human reviews every alert; fixed tuning / test split, event metrics, scripts in the repository"],
        ["Hussein et al. 2022 dataset", "Real classroom clips: phone, exchange, looking, cheat sheet, normal", "Tested PROCTA; head-turn threshold must be set per viewpoint"],
        ["Mendeley online-exam dataset", "15,048 labelled frames of head poses", "Tested the head-direction signal (precision 1.00, recall 0.90)"]])

    gap = table(["", "Robot studies (Ahmad, Mubin)", "Vision systems (OEP, Cheatomaly, Keerthana, Haider)", "PROCTA"], [
        ["Detects behaviour automatically", "partly / no", "yes", "yes"],
        ["Measures detection accuracy", "no", "frame or clip accuracy", "event precision, recall, false alerts per hour, duplicates, delay"],
        ["Handles allowed look-alikes", "no", "no (named as the main error source)", "yes: calculator, desk objects, clock, invigilator, single look"],
        ["Time and repetition", "count of peeks", "per frame, or a window (OEP)", "confirmation, repeat rules, one alert per student"],
        ["Observer", "static robot, 2-4 students", "fixed camera, often 1 student", "walking robot, 30 students"]])


    # ---- results, dataset by dataset
    def heat(row_labels, cols, val, correct, total=None):
        """Confusion matrix with cells shaded by their share of the row; correct cells green, wrong ones orange."""
        head = "".join(f"<th>{c}</th>" for c in ["True \\ reported"] + cols)
        body = ""
        for key, lab in row_labels:
            vals = [val(key, c) for c in cols]
            n = total(key) if total else sum(vals)
            cells = ""
            for c, v in zip(cols, vals):
                frac = v / n if n else 0
                ck = correct.get(key)
                kind = "ok" if (c in ck if isinstance(ck, tuple) else c == ck) else "bad"
                a = 0.10 + 0.70 * frac if v else 0
                cells += f'<td class="{kind}" style="--a:{a:.2f}">{v:,}</td>'
            body += f"<tr><td>{lab}</td>{cells}</tr>"
        return f'<div class="tw"><table class="cm heat"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    sc = json.loads((ROOT / "results/sim_exp3/confusion.json").read_text(encoding="utf-8"))
    srows = [(r, r[0].upper() + r[1:]) for r in sc["rows"]]
    scorr = {"phone": "phone", "head turn": "head turn", "short peeks": "head turn", "paper pass": "exchange",
             "look-alike: phone": "no alert", "look-alike: head turn": "no alert", "look-alike: exchange": "no alert",
             "only writing": "no alert"}

    def sim_cm(rule):
        m = sc["rules"][rule]
        return heat(srows, sc["cols"], lambda k, c: m.get(f"{k}|{c}", 0), scorr)
    cm_sim_frame, cm_sim_procta = sim_cm("frame"), sim_cm("procta")
    cm_sim_ahmad, cm_sim_temporal = sim_cm("ahmad"), sim_cm("temporal")

    # 15 students instead of 30 (same exams, same 5 cheaters, same settings)
    s15 = json.loads((ROOT / "results/sim_exp3_n15/summary.json").read_text(encoding="utf-8"))
    o15, e15 = s15["overall"], ev["webots_sim_exp3_n15"]
    m30 = json.loads((ROOT / "results/sim_exp3/misses.json").read_text(encoding="utf-8"))
    m15 = json.loads((ROOT / "results/sim_exp3_n15/misses.json").read_text(encoding="utf-8"))

    def arrow(a, b):
        return f'{a} <span class="ar">&rarr;</span> <b>{b}</b>'

    def rn(rule):
        a, b, ea, eb = o3[rule], o15[rule], e3[ekey[rule]], e15[ekey[rule]]
        ip = lambda o: f'{o["innocents_flagged"]}/{o["innocents"]}'
        return [dict(rules)[rule],
                arrow(f'{a["caught"]}', f'{b["caught"]}'),
                f'{b["caught_ci95"][0] * 100:.0f}-{b["caught_ci95"][1] * 100:.0f} %',
                arrow(f'{ea["false_per_hour"]:,.0f}', f'{eb["false_per_hour"]:,.0f}'),
                arrow(f'{a["false_alerts"] / (20 * 30):,.2f}', f'{b["false_alerts"] / (20 * 15):,.2f}'),
                arrow(ip(a), ip(b)),
                arrow(f'{ea["precision"]:.2f}', f'{eb["precision"]:.2f}'),
                arrow(f'{ea["delay_median_s"]:.0f} s', f'{eb["delay_median_s"]:.0f} s')]

    n15 = table(["Rule (30 &rarr; 15 students)", "Cheaters caught (of 100)", "95 % CI, 15 students", "False alerts / hour",
                 "False alerts per student per exam", "Innocent look-alike students flagged", "Event precision",
                 "Median delay"], [rn(r) for r, _ in rules], "num", hl_row=3)
    n15_roles = table(["Cheating behaviour (20 each)", "Frame-level 30", "Frame-level 15", "PROCTA 30", "PROCTA 15"],
                      [[n, o3["frame"]["per_role"][k]["caught"], o15["frame"]["per_role"][k]["caught"],
                        o3["procta"]["per_role"][k]["caught"], f'<b>{o15["procta"]["per_role"][k]["caught"]}</b>']
                       for k, n in roles], "num")
    n15_miss = table(["PROCTA's cheaters", "30 students", "15 students"], [
        ["Caught", m30["caught"], f'<b>{m15["caught"]}</b>'],
        ["Missed: never detected (robot elsewhere, phone hidden)", m30["never_detected"], m15["never_detected"]],
        ["Missed: detected in less than 30 % of the frames", m30["detected_under_30pct"], m15["detected_under_30pct"]],
        ["Missed: detected, but not confirmed", m30["detected_not_confirmed"], m15["detected_not_confirmed"]],
        ["Robot: walks to a student / viewpoint looks", f'{s3["robot"]["walks"]} / {s3["robot"]["looks"]}',
         f'{s15["robot"]["walks"]} / {s15["robot"]["looks"]}']], "num")
    sc15 = json.loads((ROOT / "results/sim_exp3_n15/confusion.json").read_text(encoding="utf-8"))
    cm15 = {r: heat(srows, sc15["cols"], (lambda m: lambda k, c: m.get(f"{k}|{c}", 0))(sc15["rules"][r]), scorr)
            for r in ("frame", "procta")}


    hrows = [("phone", "Phone (8)"), ("exchange", "Exchange (4)"), ("looking", "Looking at neighbour (4)"),
             ("cheat sheet", "Cheat sheet (4)"), ("normal", "Normal (16)")]
    hcorr = {"phone": "phone", "exchange": "exchange", "looking": "head turn", "cheat sheet": "no alert",
             "normal": "no alert"}

    def hus_cm(key):
        m = cm[key]
        return heat(hrows, cols, lambda k, c: m.get(f"{k}|{c}", 0), hcorr)
    cm_frame, cm_temp = hus_cm("test/frame"), hus_cm("test/improved_exp")

    mvals = {("turned", "Turned"): 5739, ("turned", "Not turned"): 618, ("not", "Turned"): 0, ("not", "Not turned"): 8691}
    cm_mend = heat([("turned", "Head turned sideways (6,357)"), ("not", "Facing screen, up or down (8,691)")],
                   ["Turned", "Not turned"], lambda k, c: mvals[(k, c)], {"turned": "Turned", "not": "Not turned"})
    cvals = {("t", "Frame-level: alert"): 24, ("t", "Frame-level: none"): 0, ("t", "Temporal: alert"): 19,
             ("t", "Temporal: none"): 5, ("n", "Frame-level: alert"): 0, ("n", "Frame-level: none"): 36,
             ("n", "Temporal: alert"): 0, ("n", "Temporal: none"): 36}
    cm_mend_clip = heat([("t", "Turned clips (24)"), ("n", "Other clips (36)")],
                        ["Frame-level: alert", "Frame-level: none", "Temporal: alert", "Temporal: none"],
                        lambda k, c: cvals[(k, c)],
                        {"t": ("Frame-level: alert", "Temporal: alert"), "n": ("Frame-level: none", "Temporal: none")},
                        total=lambda k: 24 if k == "t" else 36)
    mend_t = table(["Measure", "Value"], [["Precision (head turned, per frame)", "1.00"],
                                          ["Recall (head turned, per frame)", "0.90"], ["Accuracy", "0.96"],
                                          ["False turns on facing / up / down frames", "0 of 8,691"]], "num")
    t1_t = table(["Rule", "Alerts", "Per minute"], [["Frame-level (basic detector)", "908", "201"],
                                                    ["Temporal (3-s rule)", "63", "13.9"],
                                                    ["<b>PROCTA</b>", "<b>26</b>", "<b>5.8</b>"]], "num", hl_row=2)
    t1_checks = table(["13 cases checked by eye", "Count"], [
        ["Correct alerts (phone, head turn, looking down)", "4"],
        ["Detector errors (pencil cases, a calculator taken for a phone)", "3"],
        ["Exchange: plausible", "1"], ["Exchange: likely wrong (rows overlap in the image)", "3"],
        ["2-s phone use, not alerted (by design: too short)", "1"], ["Writing posture, correctly not alerted", "1"]], "num")
    glance = table(["Dataset", "What it tests", "Headline measure", "Frame-level", "PROCTA"], [
        ["Simulated exam hall (v3)", "phone, head turn, peeks, paper pass; 150 look-alikes; everyday movements",
         "false alerts per exam", "1,380", "<b>0.1</b>"],
        ["", "", "cheaters caught (of 100)", "69", "15"],
        ["Real classroom (Hussein)", "phone, exchange, looking; cheat sheet and normal clips",
         "false alerts on clips with nothing to flag", "20", "<b>0</b>"],
        ["", "", "event recall", "0.86", "0.29"],
        ["Online head poses (Mendeley)", "the head-direction signal", "precision / recall per frame", "1.00 / 0.90", "same signal"],
        ["Own recording (Test_1)", "alerts an invigilator would open", "alerts in 4.5 min", "908", "<b>26</b>"]],
        "num n3")


    def dtable(rows):
        return table(["Design choice", "What we use", "Why", "Backing"], rows, "design")

    d_compare = dtable([
        ["Paired comparison", "Every rule scores exactly the same camera frames from one robot run",
         "Differences can only come from the rule, not from what the robot happened to see",
         "OEP compared its system and three human proctors on the same videos; Cheatomaly compared variants under one fixed protocol"],
        ["Basic detector (baseline)", "Frame-level: an alert whenever one frame shows the behaviour",
         "This is how typical published systems decide", "Keerthana et al. 2026 (YOLOv8n phone &ge; 0.45, head yaw &gt; 25&deg;, per frame); Haider et al. 2025 (per-frame head angle)"],
        ["Published second baseline", "Ahmad &amp; Refik rule: each second of looking = a peek, 3 peeks = alert",
         "Compare against a rule someone else designed, not only our own", "Ahmad &amp; Refik 2022 (robot invigilator, same peek rule)"],
        ["Ablation", "Temporal only, then temporal + context (PROCTA)", "Shows what time and what context each contribute",
         "Thesis brief (B0-B3 configurations); Cheatomaly (ablation of aggregation)"]])
    d_grid = table(
        ["", "Ahmad &amp; Refik 2022", "Mubin et al. 2020", "Hussein et al. 2022", "Cheatomaly 2026", "OEP (Atoum)",
         "Keerthana 2026", "Haider 2025", "PROCTA v3"],
        [["Setting", "lab, robot invigilator", "usability lab, robot invigilator", "real classroom, paper exam",
          "real classrooms (public video)", "online exam", "online exam", "real exam hall", "simulated exam hall"],
         ["Students watched at once", "2 (pairs)", "4 in a row", "2 side by side", "a whole class", "1", "1",
          "~60 per day", "30"],
         ["Participants", "26 in person", "56 (48 analysed)", "8", "-", "24", "47", "6 days of exams", "600 student-exams"],
         ["Share who cheat", "12-19 % attempted", "&le; 17 % copied", "33 of 37 clips", "56 % of test frames",
          "~20 % of the time (real &asymp; 1 %)", "24 of 47 scripted", "-", "5 of 30 (17 %)"],
         ["Session length", "5 min", "18 min", "5-14 s clips", "~20 s clips", "~17 min", "45 min", "real exams",
          "3 min &times; 20 exams"],
         ["Camera", "webcam + Nao", "phone, 1.5 m in front", "~3 m in front", "fixed surveillance", "webcam + glasses camera",
          "webcam &lt; 2 m", "fixed camera", "robot head, 1.3 m, moving"],
         ["Conditions varied", "none", "none", "none", "lighting and angle named as errors", "none", "none",
          "seating distance named as an error", "light, distance, occlusion, look-alikes"],
         ["Look-alikes / everyday movement", "no", "no", "no", "named as main error", "no",
          "61 % of false positives", "yawning, scratching", "6 roles + ~4 movements per student"]],
        "studygrid", hl=8)

    d_scenario = dtable([
        ["Students in the hall", "30 students per exam",
         "The robot studies watched only 2-4 students, and Mubin et al. say a static robot cannot watch more unless it moves. Real exam halls are larger. 30 is the group one invigilator must supervise",
         "Ahmad &amp; Refik: 2; Mubin et al.: 4 (\"a static robot invigilator can only monitor and control a low number of students effectively, unless it can navigate around the classroom\"); Haider et al.: ~60 per day in a real hall; JCQ ICE 12.8(2): one invigilator per 30"],
        ["Cheaters per exam", "5 cheating students of 30 (17 %); one paper pass also involves a neighbour",
         "At the top of what real students did, so each exam has enough cases to measure, while 25 students stay honest",
         "Ahmad &amp; Refik: 12-19 % attempted to cheat; Mubin et al.: 4 of 24 copied (&le; 17 %). Datasets are far denser: Cheatomaly 56 % of test frames, OEP 20 % of the time (authors: real &asymp; 1 %)"],
        ["Which cheating", "2 phone (once, three times), 1 head turn, 1 short peeks, 1 paper pass",
         "Phone and under-desk use is the largest group, so it gets two cheaters; each other type once, so results are reported per behaviour",
         "Cheatomaly: phone + under-table 64 %, looking 12 %, passing 11 %, cheat sheet 13.5 % (not modelled); Ahmad &amp; Refik: peeking"],
        ["Phone hidden in the lap", "Phone held below the desk, visible only from beside the student",
         "Real students hide the phone; a phone on the desk is too easy", "Cheatomaly: under-table material 24 %; OEP and Hussein: phones held low or under the desk"],
        ["How long cheating lasts", "Phone 6-20 s; head turns 2 &times; 5-9 s; short peeks 3 &times; 1-2.5 s, 3-8 s apart; paper pass 2.5-5 s",
         "Real cheating is short and repeated; a single look is never an alert",
         "Mubin et al.: looking at a neighbour 0.24 % of the session (~2.6 s per student); Ahmad &amp; Refik: peeks counted in 1-s units, 3 peeks = warning; OEP (estimated from its charts): reading ~6 s, talking ~13 s, phone use ~38 s"],
        ["Innocent look-alikes", "6 roles: calculator, hands in the lap, single look, clock, glance, hand-in to the invigilator",
         "These are what make detectors raise false alerts", "Keerthana: dark calculators and notebook edges 16 % of false positives; Nigam et al.: a calculator flagged as a phone; supervisor email: calculator, clock, papers"],
        ["Everyday movements", "Every student, about one every 50 s, 1-10 s: stretching, fixing clothes, touching the face, scratching, head on hand, posture, papers, looking around",
         "Real students are never still, and these movements are the main cause of false alerts",
         "Keerthana: reading head movements 61 %, hand at the face 23 % of false positives; Cheatomaly: posture, pens, papers, repeated head movements; Haider: yawning, glancing, scratching; Malhotra &amp; Chhabra: a stretch taken for signalling. The rate of one per 50 s is an assumption"],
        ["Exam length and amount", "180 s per exam, 20 test exams = 1 h of exam and 30 student-hours",
         "Long enough for repeated behaviour; 20 exams give confidence intervals; the total is close to the largest study",
         "Sessions: Ahmad &amp; Refik 5 min, OEP ~17 min, Mubin 18 min, Keerthana 45 min (47 &times; 45 min &asymp; 35 student-hours, ours 30)"],
        ["Conditions (5 exams each)", "Easy: cheaters in the front rows, normal light. Look-alikes: every innocent role twice. Hard: back rows, lights dimmed, an invigilator walking. Mixed: dimmed, walking, a bag blocking an aisle",
         "Each condition is a failure cause named in the studies, so results show where the method breaks",
         "Cheatomaly: lighting, camera angle and occlusion by hands and desks cause errors; Haider: seating distance and camera quality disturb calibration; Malhotra &amp; Chhabra: low light. None of the robot studies varied conditions"],
        ["Dimmed light", "Lights at 35 % for 45 s in hard and mixed exams", "Tests the detector below normal light",
         "Cheatomaly and Malhotra &amp; Chhabra: lighting causes errors; Ahmad &amp; Refik and Mubin: not varied. The 35 % level is an assumption"]])
    d_rules = dtable([
        ["Temporal confirmation", "Phone 1.5 s, paper 1 s, head turn 3 s; seen in &ge; 60 % of frames",
         "A real behaviour lasts; detector glitches do not", "OEP: a 5-s window works best (3-7 s tested); Haider: duration tracking"],
        ["Repeated looks", "2 confirmed turns in 60 s, or 3 short looks (&ge; 1 s) in 30 s", "One glance is normal; repeated looking is not",
         "Ahmad &amp; Refik (3 peeks); thesis brief (&ge; 3 deviations of &ge; 1 s in 30 s)"],
        ["Exam context", "Calculator and desk objects are not phones; clock, board and invigilator hand-in are allowed",
         "The same movement can be normal or cheating depending on the exam", "Cheatomaly and OEP name context as the open problem; OEP: the definition depends on the exam"],
        ["One alert per student", "Repeats within 30 s are merged into the open alert", "An invigilator should open one alert per incident",
         "Supervisor requirement (duplicate reports); OEP: human proctors already produce 20-54 false alarms / h"],
        ["Human in the loop", "Every alert is evidence for an invigilator; the system never decides", "Detection is never perfect",
         "Nigam et al. 2021 and Malhotra &amp; Chhabra 2026 reviews; OEP proposes human inspection"]])
    d_robot = dtable([
        ["A walking robot", "Watches from viewpoints and walks beside a student to check", "A static robot sees only a few students",
         "Mubin et al.: a static robot invigilator can monitor only a few students unless it navigates"],
        ["Different angles", "Front centre and both front corners (P0, P3, P4); changes angle at least every 25 s", "Students hidden from one angle are visible from another",
         "Cheatomaly: camera angle and occlusion cause misses"],
        ["Walk only when unsure", "Walks only for hands below the desk; a phone above the desk gets a look", "Walking costs time in which others are not watched",
         "Measured in our tuning exams (walking for every candidate cost most of the exam)"],
        ["Distance", "Never closer than 1 m to a student", "Invigilators keep a short, respectful distance", "Mubin et al.: invigilator ~1.5 m from the students"],
        ["Robot size", "Unitree G1 humanoid (~1.3 m)", "A small robot was not taken seriously", "Mubin et al. and Ahmad &amp; Refik: Nao (58 cm) seen as cute; a taller robot recommended"]])
    d_eval = dtable([
        ["Metrics", "Event precision and recall, false alerts per hour, duplicates per event, delay, confusion matrices",
         "What an invigilator experiences, not frame accuracy", "Supervisor email; OEP: instance-based rate and false alarms per cheat-free minute"],
        ["Tuning vs testing", "Settings fixed on 4 tuning exams; 20 test exams run once; classroom data split by student",
         "No tuning on the test data", "Supervisor rule; Malhotra &amp; Chhabra: 30 % of studies cannot be reproduced"],
        ["Repetitions", "20 test exams per version, 95 % Wilson intervals", "Shows how certain each number is", "Cheatomaly: repeated runs with mean &plusmn; SD"],
        ["Several datasets", "Simulation, a real classroom set, an online head-pose set, our recording", "Results must hold beyond our own data",
         "Supervisor email; Malhotra &amp; Chhabra: 40 % of studies test only one model"],
        ["Labelling our recordings", "Two annotators, agreement reported", "Ground truth must be checkable", "Mubin et al. (second coder, &kappa; 0.6-0.75); Cheatomaly (two annotators)"]])
    d_env = dtable([
        ["One robot per hall", "30 students, one robot", "One robot takes the load of one human invigilator",
         "JCQ ICE 12.8(2): at least one invigilator for each group of 30 candidates or fewer; Mubin et al.: a robot must navigate to watch more than a few students"],
        ["Desk spacing", "Single desks, 1.25 m clear gap: 2.05 m between chair centres sideways, 1.75 m front to back",
         "Exam halls must stop students seeing each other's work; we meet the minimum with room to spare, so the robot can walk the aisles",
         "JCQ ICE 11.10: at least 1.25 m centre to centre of candidates' chairs, in all directions"],
        ["Layout", "5 rows &times; 6 desks, everyone facing the front; every seat has an ID (R1S1 ... R5S6)",
         "A head turn sideways means the same thing for every student; alerts name a seat, like a seating plan",
         "JCQ ICE 11.11: candidates should face the same direction; 11.14: a seating plan with each candidate's position"],
        ["Clock and board", "Wall clock on the side wall, board and invigilator desk at the front",
         "Looking at the clock, the board or handing in to the invigilator are allowed head turns that a detector must not flag",
         "JCQ ICE 11.8: a clock visible to each candidate; 11.9: a board visible to all; supervisor email (looking at a clock)"],
        ["Hall size", "18 &times; 16 m, ceiling 3.6 m", "Follows from 30 desks, the aisles and a space at the back where the robot starts",
         "Derived from the layout above (not taken from a study)"],
        ["Lighting", "Normal light; in half of the exams (hard and mixed) the lights dim to 35 % for 45 s",
         "Halls are not always evenly lit; dimming tests the detector below normal light", "Classroom lighting norm EN 12464-1: about 300-500 lx (lighting-maker summaries); Cheatomaly: lighting causes errors. The 35 % level is an assumption"],
        ["Invigilator walking", "In half of the exams a human invigilator walks down an aisle and can block the robot's view",
         "Real halls have people moving in them; occlusion is a known failure", "Cheatomaly: occlusion and camera angle cause misses"],
        ["Robot speed", "At most 0.9 m/s, turning 0.9 rad/s", "A slow, quiet walk among seated students; the same speed as the simulated invigilator, so walking costs the same time",
         "Below a person's comfortable walk of 1.27-1.46 m/s (Bohannon 1997) and below the G1's listed top speed of about 2 m/s. The exact value is our choice"],
        ["Changing viewpoint", "5 viewpoints (front centre, both front corners, two side gaps); stays 12 s, moves after at most 25 s to the angle that has seen the students least recently",
         "From one place some students are always hidden or far away; a human invigilator must be able to see every student",
         "JCQ ICE 12.9: invigilators must always be able to see each candidate; Cheatomaly: camera angle and occlusion cause misses. The 12 s / 25 s values were set on tuning exams"],
        ["Walking to a student", "Only for hands below the desk, never closer than 1 m",
         "That is the one doubt a front view cannot settle; every walk leaves the rest of the hall less watched", "Mubin et al.: invigilator ~1.5 m from students; our tuning exams"],
        ["Camera", "Head camera, 69&deg; horizontal view, about 1.26 m high, 7&deg; down, 960 &times; 540 at about 15 frames/s",
         "Matches the real robot's head camera, so what the simulated robot sees is what the real one could see",
         "Unitree G1 documentation: head D435i camera, height 1.32 m; Intel D435i: colour view 69&deg; &times; 42&deg;. Frame rate is our choice"]])
    d_assume = table(["Choice", "What we use", "Status"], [
        ["Room size", "30 students, 5 &times; 6 desks", "backed by exam rules (JCQ), not by a robot study: the robot studies used 2-4 students and call for more"],
        ["Robot timing", "12 s per viewpoint, 25 s at most, 0.9 m/s", "our choice, fixed on the 4 tuning exams before testing"],
        ["Dimmed light level", "35 % for 45 s", "assumption; real lux not measured"],
        ["Exam length", "180 s per simulated exam", "limitation: real studies used 5-18 min sessions (Ahmad &amp; Refik 5 min, OEP 17 min, Mubin 18 min)"],
        ["Detector confusion rates", "Hand at the face read as a phone in 15 % of frames, etc.", "assumption, guided by Keerthana's false-positive shares; to be measured on staged recordings"]])

    cm15_frame, cm15_procta = cm15["frame"], cm15["procta"]
    import sys
    sys.path.insert(0, str(ROOT / "sim"))
    import hall_layout as HL

    def seatmap(n, title):
        """Hall plan seen from above, front (board, robot start) at the top; filled desk = a student sits there."""
        occ = set(HL.occupied_seats(n))
        W, D, gx, gy, x0, y0 = 34, 22, 10, 14, 44, 40
        w = x0 + HL.SEATS * (W + gx) + 6
        h = y0 + HL.ROWS * (D + gy) + 8
        out = [f'<svg viewBox="0 0 {w} {h}" class="seatmap" role="img" aria-label="{title}">',
               f'<text x="{w / 2}" y="13" class="sm-t" text-anchor="middle">{title}</text>',
               f'<rect x="{x0}" y="20" width="{HL.SEATS * (W + gx) - gx}" height="6" rx="2" class="sm-board"/>',
               f'<text x="{x0 - 6}" y="27" class="sm-l" text-anchor="end">front</text>']
        for r in range(1, HL.ROWS + 1):
            y = y0 + (r - 1) * (D + gy)
            out.append(f'<text x="{x0 - 6}" y="{y + D / 2 + 4}" class="sm-l" text-anchor="end">row {r}</text>')
            for c in range(1, HL.SEATS + 1):
                x = x0 + (c - 1) * (W + gx)
                cls = "sm-occ" if f"R{r}S{c}" in occ else "sm-emp"
                out.append(f'<rect x="{x}" y="{y}" width="{W}" height="{D}" rx="3" class="{cls}"/>')
        out.append("</svg>")
        return "".join(out)

    seatmaps = (f'<div class="maps">{seatmap(30, "Main experiment: 30 students")}'
                f'{seatmap(15, "This test: 15 students")}</div>'
                '<p class="legend"><span class="sw occ"></span> a student sits here &nbsp; '
                '<span class="sw emp"></span> empty desk (still there, still blocks the view)</p>')
    glossary = table(["Measure", "What it means", "Better when"], [
        ["Cheaters caught", "Of the 100 cheating students (5 per exam &times; 20 exams), how many got an alert of the right type while they cheated", "higher"],
        ["95 % CI", "The range the true catch rate is likely in, given only 100 cheaters. If two ranges overlap, the difference may be chance", "narrow"],
        ["False alerts / hour", "Alerts where nothing was cheating, per hour of exam (the 20 exams of 3 min = 1 hour). This is what an invigilator has to check for nothing", "lower"],
        ["False alerts per student per exam", "The same, divided by the number of students. Fair when the class size changes", "lower"],
        ["Innocent look-alike students flagged", "Students given an allowed action that looks like cheating (calculator, clock, one look ...) who got an alert", "lower"],
        ["Event precision", "Of all alerts, the share that point at real cheating (1.00 = every alert is right)", "higher"],
        ["Median delay", "Seconds from the start of the cheating to the alert", "lower"]], "gloss")
    k15 = (o3["procta"], o15["procta"], e3[ekey["procta"]], e15[ekey["procta"]])
    tiles15 = (
        '<div class="tiles t15">'
        f'<div class="tile"><span class="k">PROCTA false alerts per hour</span><span class="v">{k15[2]["false_per_hour"]:.0f} <i>&rarr;</i> {k15[3]["false_per_hour"]:.0f}</span><span class="s">unchanged</span></div>'
        f'<div class="tile"><span class="k">Innocent look-alike students flagged by PROCTA</span><span class="v">{k15[0]["innocents_flagged"]} <i>&rarr;</i> {k15[1]["innocents_flagged"]}</span><span class="s">of {k15[0]["innocents"]} and {k15[1]["innocents"]}</span></div>'
        f'<div class="tile"><span class="k">Cheaters caught by PROCTA</span><span class="v">{k15[0]["caught"]} <i>&rarr;</i> {k15[1]["caught"]}</span><span class="s">of 100; inside the uncertainty</span></div>'
        f'<div class="tile"><span class="k">Frame-level false alerts per student per exam</span><span class="v">{o3["frame"]["false_alerts"] / 600:.0f} <i>&rarr;</i> {o15["frame"]["false_alerts"] / 300:.0f}</span><span class="s">the basic detector gets worse</span></div>'
        '</div>')
    m30_never, m15_never = m30["never_detected"], m15["never_detected"]
    ahmad30 = f'{o3["ahmad"]["innocents_flagged"] / o3["ahmad"]["innocents"]:.0%}'.replace("%", " %")
    ahmad15 = f'{o15["ahmad"]["innocents_flagged"] / o15["ahmad"]["innocents"]:.0%}'.replace("%", " %")
    sys.path.insert(0, str(ROOT / "scripts"))
    import report_v4
    v4 = report_v4.section(table, say, o3, "results/sim_exp4")
    css = CSS
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PROCTA Progress Report</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;600&display=swap" rel="stylesheet">
<style>{css}</style></head><body><main>

<header class="top">
<p class="eyebrow">Bachelor thesis &middot; supervisor: Prof. Slim Abdennadher &middot; November 2026</p>
<h1>PROCTA: reliable alerts from a robot invigilator</h1>
<p class="lead">Temporal and contextual analysis removes almost all false alerts on every dataset tested, from real classroom
video to 100 simulated cheaters among realistic, fidgeting students. Recall is the open problem, and the measurements show why:
most missed cheaters were never or only briefly seen.</p>
</header>

<section class="tiles">
<div class="tile"><span class="k">False alerts per simulated exam</span><span class="v">1,380 <i>&rarr;</i> 0.1</span><span class="s">frame-level vs PROCTA, 20 exams</span></div>
<div class="tile"><span class="k">Innocent look-alike students flagged</span><span class="v">149 <i>&rarr;</i> 2</span><span class="s">of 150, same frames</span></div>
<div class="tile"><span class="k">False alerts on real classroom clips with nothing to flag</span><span class="v">20 <i>&rarr;</i> 0</span><span class="s">Hussein dataset, test students</span></div>
<div class="tile"><span class="k">Alerts on our own exam recording</span><span class="v">908 <i>&rarr;</i> 26</span><span class="s">Test_1, 4.5 min, 6 students</span></div>
</section>

<section class="script"><h2>What to say (about 2 minutes)</h2><ol>
<li><b>Question.</b> "Can temporal and contextual analysis make exam-room alerts reliable, compared with a basic detector that alerts on every frame?"</li>
<li><b>What I built.</b> "Not a new detector: a verification layer on top of YOLOv8 and pose, on a walking robot. It turns noisy frame detections into a few alerts that a human invigilator reviews."</li>
<li><b>How I tested it.</b> "On five datasets: two published ones (a real classroom set and an online head-pose set), my own recording, and a simulated exam hall with 100 cheaters among students who fidget like real people."</li>
<li><b>Main result.</b> "False alerts drop on every dataset: from 1,380 to 0.1 per simulated exam; innocent look-alike students flagged from 149 to 2 of 150; on real classroom clips with nothing to flag from 20 to 0; on my recording from 908 alerts to 26."</li>
<li><b>Class size.</b> "With 15 students instead of 30 and the same 5 cheaters, PROCTA keeps 3 false alerts per hour and 2 flagged innocents, and catches 19 instead of 15; the change is within the uncertainty."</li>
<li><b>Against a published rule.</b> "The Ahmad &amp; Refik robot-invigilator rule on the same frames catches 12 of 100 with 1 false alert per exam and flags 11 innocent students. PROCTA catches 15 with 0.1 false alerts and flags 2."</li>
<li><b>Head direction on public data.</b> "On 15,048 labelled frames, my head-turn signal has precision 1.00 and recall 0.90, and never confuses looking down with looking sideways."</li>
<li><b>Weak point, said openly.</b> "Recall is low: 15 %. 76 of the 85 misses were never or only briefly seen by the single robot, and on real video the phone detector flickers at 3 m. So the next problem is coverage and the detector, not the decision rule."</li>
<li><b>Gap.</b> "Robot-invigilator studies never measure detection accuracy; vision papers report frame accuracy and ignore allowed look-alikes. Two of them name context as the open problem. That is what PROCTA adds, measured in false alerts per hour."</li>
<li><b>Next.</b> "A stronger phone detector, better coverage, per-student head calibration, labelling my recording with two annotators, and staged mock exams."</li>
</ol></section>

<section><h2>1. Question and contribution</h2>
<p><b>Research question.</b> Can temporal and contextual analysis improve the reliable detection of predefined exam-room events
(phone use, passing material, looking at a neighbour) compared with simple frame-level detection?</p>
<p><b>Contribution.</b> Not a new detector: a verification layer on top of a standard detector (YOLOv8 + pose), on a walking
humanoid robot. It turns noisy frame detections into few alerts that a human invigilator reviews. The same frames always go to
every rule, so the comparison isolates the rule.</p>
<div class="rules">
<div><h3>Frame-level (basic detector)</h3><p>An alert whenever one frame shows the behaviour. This is what published systems do.</p></div>
<div><h3>Ahmad &amp; Refik rule</h3><p>Published robot-invigilator rule: every second of looking at a neighbour is a peek; 3 peeks give a warning.</p></div>
<div><h3>Temporal only</h3><p>The behaviour must last (phone 1.5 s, paper 1 s, head turn 3 s, seen in &ge; 60 % of frames); one alert per student.</p></div>
<div class="pc"><h3>PROCTA</h3><p>Temporal + exam context (calculator, desk objects, clock, invigilator hand-in are allowed); a head turn alerts when repeated (2 turns in 60 s, or 3 short looks in 30 s).</p></div>
</div></section>

<section><h2>2. Datasets tested</h2>
<div class="ds"><h3>Real classroom: Hussein et al. (2022)</h3>
<p class="meta">37 clips, 5-14 s, 1080p, camera ~3 m in front of two students &middot; classes: phone, passing papers, looking at a neighbour, cheat sheet, normal &middot; split by student: tuned on 1-4, tested on 5-8</p>
<div class="grid g5">{fig("h_phone.jpg", "Phone")}{fig("h_exchange.jpg", "Passing papers")}{fig("h_looking.jpg", "Looking at a neighbour")}{fig("h_sheet.jpg", "Cheat sheet")}{fig("h_normal.jpg", "Normal")}</div>
<div class="grid g2 vids">{video("clips/hussein_classes.mp4", "Video: 4 s of each class, as recorded in the dataset (20 s)")}{video("clips/hussein_explained.mp4", "Video: PROCTA on clip v_c3_s7, half speed. Frame-level: 4 alerts for one look; temporal: 1, once the look has lasted")}</div>
<div class="wide">{fig("h_explainer.jpg", "Still from the second video: pose, head angle, and per student the label, the raw signal, frame-level alerts (orange) and the temporal alert (blue).")}</div>
{say("We tested on a published classroom dataset from Hashemite University: two students filmed from 3 m, like the robot's view, doing phone use, passing papers, looking at a neighbour, a cheat sheet, or nothing. We tuned on students 1-4 and tested once on 5-8.")}</div>

<div class="ds"><h3>Online exam head poses: Mendeley Cheating Scenario dataset</h3>
<p class="meta">60 clips, 15,048 labelled frames, 3 people &middot; 5 head directions &middot; tests the head-direction signal only</p>
<div class="grid g5">{fig("m_screen.jpg", "Facing the screen")}{fig("m_up.jpg", "Head up")}{fig("m_down.jpg", "Head down")}{fig("m_side_a.jpg", "Turned (side A)")}{fig("m_side_b.jpg", "Turned (side B)")}</div>
<div class="one">{video("clips/mendeley_poses.mp4", "Video: the five head poses as recorded in the dataset (15 s)")}</div>
{say("The second public dataset is an online-exam set with every frame labelled by head pose. It only covers head direction, so I used it to check the head-turn signal PROCTA is built on.")}</div>

<div class="ds"><h3>Our own recording: Test_1</h3>
<p class="meta">4.5 min, 6 students, phone camera at the front, calculators and pencil cases on the desks &middot; not labelled yet</p>
<div class="one">{fig("t1.jpg", "Test_1")}</div></div>

<div class="ds"><h3>Simulated exam hall (Webots), experiment v3</h3>
<p class="meta">20 test exams of 180 s, 30 students &middot; per exam 5 cheaters and 6 innocent look-alike students &middot; every student also makes everyday movements (~4 per exam each) &middot; settings fixed on 4 separate tuning exams</p>
<div class="grid g2">{fig("sim_movements.jpg", "Everyday movements: resting the head on a hand, touching the face, arranging papers, stretching, a short peek, a glance")}{fig("sim_demo.jpg", "Demo exam: robot camera with PROCTA's decisions, the 3D view, the map and every scripted event")}</div>
<div class="wide">{video("../sim_demo_v4/procta_demo_final.mp4", "Video: the demo exam (4.5 min). 6 cheaters, 7 look-alike students, 151 everyday movements; the robot changes viewpoint and walks beside a student only for hands below the desk")}</div>
{say("In the simulation every student fidgets: stretching, touching the face, resting the head on a hand. These are the false-positive causes named in the papers. The robot watches from different angles and walks to a student only when it cannot settle a doubt from where it stands.")}</div>
</section>

<section><h2>3. Experimental design and its backing</h2>
<p>Each choice in the experiment, why it was made, and the study it rests on. Choices with no published value are listed as assumptions at the end.</p>
<h3>Comparison and baselines</h3>{d_compare}
<h3>What the studies used, next to ours</h3>
<p>Each column is a study or dataset we used. The last column is our experiment. The robot studies watched 2-4 students for a few minutes in one condition; we take their rates of cheating and their behaviours, and scale up the hall.</p>{d_grid}
<h3>The exam: student count, cheaters and conditions</h3>{d_scenario}
{say("Every number in the exam comes from a study. 30 students, because the robot studies used only 2 to 4 and Mubin says a robot must move to watch more. 5 cheaters, 17 %, the top of what Ahmad &amp; Refik and Mubin observed. Two of them use a phone, because Cheatomaly found phone and under-desk use is two thirds of real cases. Looks are short and repeated, as Mubin and Ahmad &amp; Refik measured. The look-alikes and everyday movements are the false-positive causes Keerthana, Cheatomaly and Haider report. And the four conditions, light, distance and occlusion, are the failure causes Cheatomaly and Haider name.")}
<h3>The decision rules</h3>{d_rules}
<h3>The hall, the students and how the robot moves</h3>
<p>The hall follows the UK exam rules (JCQ Instructions for Conducting Examinations, 2026-27), because the robot studies give no numbers for a full hall.</p>{d_env}
{say("The hall is built to real exam rules: 30 students because one invigilator is required for every 30, desks at least 1.25 m apart, everyone facing the front, and a clock everyone can see. So one robot does one invigilator's job. It walks slower than a person, at most 0.9 m/s, changes angle so every student is seen, because an invigilator must always see every candidate, and has the same camera as the real G1.")}
<h3>The robot</h3>{d_robot}
<h3>Evaluation</h3>{d_eval}
<h3>Assumptions and limits of the design</h3>{d_assume}
{say("Every part of the experiment is backed by a study: the cheating rate by Ahmad &amp; Refik and Mubin, the behaviours and look-alikes by Cheatomaly, Keerthana and Haider, the time window and the false-alerts-per-hour measure by OEP, the walking robot by Mubin, and the published rule as a second baseline. Where no study gives a number, such as the room size, I say it is an assumption.")}
</section>

<section><h2>4. Results, dataset by dataset</h2>
<p>Every dataset is shown the same way: what was tested, the headline comparison, the full numbers, and a confusion matrix
(rows = what really happened, columns = what the rule reported; <span class="ok-k">green</span> = correct,
<span class="bad-k">orange</span> = wrong; darker = more students).</p>
<h3>At a glance</h3>{glance}

<div class="res"><h3>4.1 Simulated exam hall, experiment v3</h3>
<p class="meta">20 test exams of 180 s &middot; 30 students each &middot; 100 cheaters (phone in the lap once / 3 times, head turn twice, 3 short peeks, paper pass) &middot; 150 innocent look-alike students &middot; everyone makes everyday movements &middot; all four rules on the same robot frames</p>
{sim3}
<p class="note">Frame-level "catches" 69 % mostly by chance: it gave an honest, writing student a phone alert in 72 % of all 20-second windows.</p>
<div class="two"><div><h4>Confusion matrix: frame-level (students)</h4>{cm_sim_frame}</div><div><h4>Confusion matrix: PROCTA (students)</h4>{cm_sim_procta}</div></div>
<p class="note">Frame-level reports a phone for almost every student, including 313 of 330 who only wrote. PROCTA leaves 329 of 330 alone and
reports the right event for every student it alerts on, but leaves most cheaters unreported (see the misses below).</p>
<div class="two"><div><h4>Confusion matrix: Ahmad &amp; Refik rule</h4>{cm_sim_ahmad}</div><div><h4>Confusion matrix: temporal only</h4>{cm_sim_temporal}</div></div>
{say("On exactly the same frames, frame-level raises 1,380 false alerts per exam and flags 149 of 150 innocent students. The published Ahmad &amp; Refik rule: 1 false alert per exam, 11 innocents. PROCTA: 0.1 false alerts per exam, 2 innocents, precision 0.83.")}
<div class="two"><div><h4>False alerts from everyday movements</h4>{movements}</div>
<div><h4>Why PROCTA missed cheaters (85 of 100)</h4>
<div class="bars">
<div class="bar"><span>Never detected (robot elsewhere; phone hidden)</span><b style="--w:100%">42</b></div>
<div class="bar"><span>Detected less than 30 % of the time</span><b style="--w:81%">34</b></div>
<div class="bar"><span>Detected, but not confirmed</span><b style="--w:21%">9</b></div>
</div>
<p class="note">All 20 paper passes were never detected (2.5-5 s; a simulation limitation).</p></div></div>
{say("Everyday movements gave frame-level about 5,100 false alerts; PROCTA one. Recall is the weak point, 15 of 100, but 76 of the 85 misses were never or only briefly detected: the limit is what one robot can see.")}
<h4>Earlier runs and the demo exam</h4>{earlier}
<p class="note">Demo exam (video, 240 s): PROCTA caught 3 of 6 with 0 false alerts and ignored 7 of 7 look-alikes; frame-level caught 5 of 6 with 1,786 false alerts.</p>
</div>

<div class="res"><h3>4.2 Smaller class: 15 students instead of 30</h3>
<p class="meta">Simulation &middot; the same 20 test exams as 4.1 (seeds 201-220: 5 easy, 5 look-alike, 5 hard, 5 mixed) &middot; 15 students instead of 30 &middot; still 5 cheaters per exam &middot; nothing re-tuned</p>

<div class="two">
<div>
<h4>Why this test</h4>
<ul class="tight">
<li><b>Exam rooms differ in size.</b> The exam rules allow up to 30 students per invigilator (JCQ ICE 12.8), and many exams are smaller.</li>
<li><b>PROCTA's settings were fixed on 30-student exams.</b> If they only work at that size they are over-fitted. This test changes the class size and nothing else.</li>
<li><b>Same 5 cheaters, so a harder case.</b> 5 of 15 students (33 %) cheat instead of 5 of 30 (17 %), above the 12-19 % seen by Ahmad &amp; Refik.</li>
</ul>
<h4>Kept the same</h4>
<ul class="tight">
<li>The hall, the desks, the robot (viewpoints, speed, camera) and every rule setting</li>
<li>The 20 exams: seeds, conditions (light, distance, invigilator walking, blocked aisle), the 5 cheating behaviours and their timing</li>
<li>Everyday movements for every student (stretching, touching the face, ...)</li>
</ul>
<h4>Changed</h4>
<ul class="tight">
<li>15 desks are empty (the map on the right)</li>
<li>Look-alike exams have 9 innocent roles instead of 12, because there are only 15 seats</li>
</ul>
</div>
<div>
<h4>Who sat where</h4>
{seatmaps}
<p class="note">3 students per row, in the middle, shifted by one desk in every other row. So every row is still used (the near and far
conditions still work), every student still has a neighbour to pass a paper to, and the empty desks still hide what is under them.
In the editor the number of students can be set to anything from 2 to 30; the desks are filled the same way.</p>
</div>
</div>

<h4>The result in four numbers</h4>
{tiles15}

<h4>All four rules, 30 &rarr; 15 students</h4>
<p class="note">Each cell shows the 30-student value, then the 15-student value in bold. Same robot frames for every rule.</p>
{n15}
<details class="gl"><summary>What each measure means</summary>{glossary}</details>
{say("I halved the class and kept the 5 cheaters. PROCTA held: still 3 false alerts per hour, 2 innocent students flagged, and precision 0.87. It caught a few more cheaters, 19 instead of 15, because the robot sees each student more often, but the intervals overlap, so I do not claim an improvement. Frame-level got worse per student: about 68 false alerts per student per exam instead of 46.")}

<h4>What it means</h4>
<ol class="tight">
<li><b>PROCTA does not depend on the class size it was tuned on.</b> False alerts and flagged innocent students stay the same with half the class.</li>
<li><b>The simple rules get worse when the robot looks longer at each student.</b> With 15 students the robot shares its view among half as many people, so it sees each one more often. That gives
every per-frame rule more chances to fire on normal movement: frame-level goes from 46 to 68 false alerts per student per exam, and the
Ahmad &amp; Refik rule flags {ahmad15} of the innocent students instead of {ahmad30}. PROCTA's confirmation over time and exam context absorb this.</li>
<li><b>Recall rises a little, for the expected reason.</b> Fewer cheaters were never seen ({m30_never} &rarr; {m15_never}), so PROCTA caught 19
instead of 15. The ranges (9-23 % and 13-28 %) overlap, so this is a tendency, not a proven gain. Most cheaters are still missed because one
robot cannot see every lap at the same time.</li>
</ol>

<h4>Confusion matrices, 15 students</h4>
<p class="note">One row per student and exam. Rows: what the student really did. Columns: what the rule reported most often for that student.
Green = right (the cheating type, or no alert for an honest student), orange = wrong; darker = a larger share of the row.</p>
<div class="two"><div><h5>Frame-level (basic detector)</h5>{cm15_frame}</div><div><h5>PROCTA</h5>{cm15_procta}</div></div>
<p class="note">Frame-level reports "phone" for every student, honest or not. PROCTA leaves 191 of 193 honest and look-alike students alone,
and when it alerts, it names the right behaviour.</p>

<div class="two"><div><h4>Caught per cheating behaviour</h4>{n15_roles}</div><div><h4>Why PROCTA missed cheaters</h4>{n15_miss}</div></div>

<h4>Limits of this test</h4>
<ul class="tight">
<li>In the easy and hard exams the 5 cheaters sit in two rows that have only 6 students, so the student a paper is passed to is sometimes another cheater.</li>
<li>One class size was tested (15). A larger class (45-60, as in Haider et al.) is not possible in this hall without a second robot.</li>
<li>It is a simulation: the detector errors are modelled, not measured. The real-video results are in 4.4-4.6.</li>
</ul>
</div>

{v4}

<div class="res"><h3>4.4 Real classroom: Hussein et al. (2022)</h3>
<p class="meta">Published dataset &middot; 18 test clips (students 5-8), 2.9 min &middot; camera ~3 m in front &middot; head-turn threshold tuned on students 1-4 &middot; PROCTA's temporal rule with the robot-experiment settings (the repeat rule needs two behaviours, and each clip shows one)</p>
{hus_t}
<div class="two"><div><h4>Confusion matrix: frame-level (students)</h4>{cm_frame}</div><div><h4>Confusion matrix: temporal rule (students)</h4>{cm_temp}</div></div>
<p class="note">The temporal rule stops flagging cheat-sheet and normal students (5 wrongly reported &rarr; 1) and keeps 3 of 4 looks, but loses
most phones: YOLOv8n sees a phone held low at 3 m in too few frames. Neither rule recognises an exchange as an exchange; it shows up
as a head turn. With 2.9 min of test footage the numbers are indicative.</p>
{say("On real classroom footage the false-alert result holds: 20 false alerts on clips with nothing to flag for frame-level, 0 for the temporal rule, and no duplicates. Recall drops because the phone detector sees a phone held low at 3 m in too few frames, a detector problem I can address without training.")}
</div>

<div class="res"><h3>4.5 Online exam head poses: Mendeley dataset</h3>
<p class="meta">Published dataset &middot; 15,048 labelled frames, 60 clips, 3 people &middot; tests the head-direction signal (no phones or exchanges)</p>
{mend_t}
<div class="two"><div><h4>Confusion matrix: head-turn signal (frames)</h4>{cm_mend}</div><div><h4>Confusion matrix: per clip, frame-level vs temporal</h4>{cm_mend_clip}</div></div>
<p class="note">The 5 turned clips without a temporal alert are all shorter than 3 s (7-56 frames): a glance, not alerted by design.
Each clip holds one pose, so there is nothing for the temporal rule to filter here; this dataset checks the signal, not the false-alert benefit.</p>
{say("The head-turn signal is sound on independent data: precision 1.00, recall 0.90, and no false turns in 8,691 frames of people looking at the screen, up or down.")}
</div>

<div class="res"><h3>4.6 Our own recording: Test_1</h3>
<p class="meta">4.5 min &middot; 6 students &middot; phone camera at the front &middot; not labelled yet, so no precision or recall; alert counts and 13 cases checked by eye</p>
<div class="two"><div>{t1_t}</div><div>{t1_checks}</div></div>
{say("On my own recording, temporal analysis cuts the alerts an invigilator would have to open from 908 to 26. Labelling it with two annotators is the next step, to get real precision and recall.")}
</div>
</section>

<section><h2>5. What was used from the studies</h2>{studies}
{say("Every change to the experiment comes from a study: short peeks from Ahmad &amp; Refik and Mubin, the everyday movements from Cheatomaly, Keerthana and Haider, the time window and false alerts per hour from OEP, and the published rule as a baseline.")}</section>
<section><h2>6. Closest methods and the gap</h2>{gap}
<p class="callout"><b>Gap.</b> Robot-invigilator studies ask whether a robot deters cheating, never how reliably it detects it.
Vision systems report frame or clip accuracy and do not handle allowed look-alikes. Cheatomaly and the OEP authors name context as
the open problem. PROCTA adds temporal and contextual reasoning on a walking robot, measured in what an invigilator experiences:
alerts per hour, missed events, duplicates and delay.</p>
{say("None of the studies I read measures how reliably a robot invigilator detects cheating, or handles the things students are allowed to do. That is my contribution.")}</section>

<section><h2>7. Limitations</h2><ul>
<li><b>Coverage.</b> One robot for 30 students: 76 of 85 PROCTA misses in v3 were never or only briefly detected.</li>
<li><b>Simulated detector.</b> The simulation tests the rules and the robot; its detector is a noise model, and the confusion rates of everyday movements are assumptions.</li>
<li><b>Real data is small.</b> 2.9 min of classroom test footage; Test_1 unlabelled; the phone detector flickers at 3 m.</li>
<li><b>Not covered.</b> Talking (no audio), cheat sheets, and paper passes in the simulation (never seen).</li>
<li><b>Exam length.</b> Simulated exams last 3 min; real exams 1-2 h.</li></ul>
{say("The simulation tests the rules and the robot, not the detector; the real datasets are small. I state both, and the next steps target them directly.")}</section>

<section><h2>8. Direction</h2><ol>
<li><b>Stronger phone detector</b> (YOLO-World + CLIP, better on Test_1) on the classroom clips; same protocol, no training.</li>
<li><b>Coverage:</b> a second fixed camera or a better patrol plan, since most misses were never seen.</li>
<li><b>Per-student head calibration</b> (as Ahmad &amp; Refik), so thresholds carry over between rooms.</li>
<li><b>Label Test_1</b> with two annotators and report agreement (Cohen's &kappa;).</li>
<li><b>External data:</b> OEP (public) for false alerts per hour on long sessions; Cheatomaly requested.</li>
<li><b>Staged mock exams:</b> 4-6 students, 30-40 min, scripted cheating and look-alikes, &ge; 2 h of normal footage.</li></ol></section>

<footer><p>Sources: Ahmad &amp; Refik (2022) Front. Robot. AI 9:908013 &middot; Mubin et al. (2020) AI &amp; Society 35:981-989 &middot;
Atoum et al., Automated Online Exam Proctoring, IEEE Trans. Multimedia &middot; Alaoui Mrani et al. (2026) Front. Big Data 9:1817120 &middot;
Keerthana et al. (2026) IJCOPE 2(4) &middot; Haider et al. (2025) Automation 6:82 &middot; Nigam et al. (2021) Educ. Inf. Technol. 26 &middot;
Malhotra &amp; Chhabra (2026) Discover Education 5:207 &middot; Hussein et al. (2022) Data 7:122 &middot; Cheating Scenario Dataset in Online Exam (Mendeley Data) &middot;
JCQ, Instructions for Conducting Examinations 2026-27 (sections 11-12) &middot; Bohannon (1997) Age and Ageing 26:15-19 &middot;
Unitree G1 developer documentation &middot; Intel RealSense D435i specifications &middot; EN 12464-1 (via lighting-maker summaries).
Full tables: docs/external_evidence.md, docs/experiment.md, results/sim_exp3/summary.md.</p></footer>
</main></body></html>"""
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "PROCTA_report.html").write_text(html, encoding="utf-8")
    print(f"-> {OUT / 'PROCTA_report.html'} ({(OUT / 'PROCTA_report.html').stat().st_size / 1e6:.1f} MB)")


CSS = """
:root{--say:#1f7a45;--say-bg:#eef7f1;--say-line:#cfe6d7;--bg:#f6f7f9;--paper:#ffffff;--ink:#17202b;--muted:#5b6675;--line:#e1e5ea;--accent:#1d5fa8;--accent-soft:#e8f0fa;
--good:#1f7a45;--warn:#b25b00;--font:'Inter',system-ui,'Segoe UI',sans-serif;--head:'Space Grotesk','Inter',system-ui,sans-serif}
@media (prefers-color-scheme:dark){:root{--bg:#11151b;--paper:#181e26;--ink:#e6eaf0;--muted:#9aa5b4;--line:#2a323d;
--accent:#7fb2ee;--accent-soft:#1d2a3a;--say:#6fd39a;--say-bg:#16241d;--say-line:#24402f;--good:#5cc98a;--warn:#f0a35a;color-scheme:dark}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 var(--font)}
main{max-width:1060px;margin:0 auto;padding:40px max(20px,4vw) 64px}
h1,h2,h3,h4{font-family:var(--head);line-height:1.25;text-wrap:balance;margin:0}
h1{font-size:34px;font-weight:600;margin:6px 0 14px}
h2{font-size:23px;font-weight:600;margin:0 0 18px;padding-top:6px}
h3{font-size:17px;font-weight:600;margin:28px 0 10px}
h4{font-size:14px;font-weight:600;margin:22px 0 8px;color:var(--muted);text-transform:uppercase;letter-spacing:.05em}
p{margin:0 0 12px;max-width:78ch}
section{background:var(--paper);border:1px solid var(--line);border-radius:10px;padding:28px 30px;margin:22px 0}
.top{padding:8px 2px 4px}
.eyebrow{color:var(--muted);font-size:13px;letter-spacing:.04em;text-transform:uppercase;margin:0}
.lead{font-size:17px;color:var(--ink);max-width:72ch}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;background:none;border:0;padding:0}
.tile{background:var(--paper);border:1px solid var(--line);border-radius:10px;padding:16px 18px;display:flex;flex-direction:column;gap:6px}
.tile .k{font-size:12.5px;color:var(--muted);line-height:1.35}
.tile .v{font-family:var(--head);font-size:26px;font-weight:600;font-variant-numeric:tabular-nums;color:var(--accent)}
.tile .v i{font-style:normal;color:var(--muted);font-size:20px;padding:0 2px}
.tile .s{font-size:12px;color:var(--muted)}
.rules{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:16px}
.rules>div{border:1px solid var(--line);border-radius:8px;padding:12px 14px}
.rules h3{margin:0 0 6px;font-size:15px}
.rules p{font-size:13.5px;color:var(--muted);margin:0}
.rules .pc{border-color:var(--accent);background:var(--accent-soft)}
.ds{padding:6px 0 18px;border-bottom:1px solid var(--line);margin-bottom:10px}
.ds:last-child{border-bottom:0}
.ds h3{margin-top:14px}
.meta{font-size:13.5px;color:var(--muted)}
.grid{display:grid;gap:12px;margin-top:10px}
.g5{grid-template-columns:repeat(5,1fr)}.g2{grid-template-columns:1fr 1fr}
figure{margin:0}
figure img{width:100%;height:auto;display:block;border-radius:6px;border:1px solid var(--line)}
figcaption{font-size:12.5px;color:var(--muted);margin-top:6px;line-height:1.4}
.wide{margin-top:14px}.one{max-width:620px;margin-top:10px}
.tw{overflow-x:auto;margin:6px 0 4px}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{padding:9px 11px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font-size:12px;color:var(--muted);font-weight:600;background:var(--bg)}
table.num td{font-variant-numeric:tabular-nums;white-space:nowrap}
table.num td:first-child{white-space:normal;min-width:10em}
table.n2 td:nth-child(2),table.n2 th:nth-child(2){text-align:left!important}
tr.hl td{background:var(--accent-soft);font-weight:600}
table.num td:not(:first-child),table.num th:not(:first-child){text-align:right}
table.cm td:not(:first-child){text-align:center}table.cm th:not(:first-child){text-align:center}
tbody tr:last-child td{border-bottom:0}
td.hl,th.hl{background:var(--accent-soft)}
.note{font-size:13.5px;color:var(--muted);margin-top:10px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:24px}
.two>div{min-width:0}
.bars{display:flex;flex-direction:column;gap:8px;margin:8px 0}
.bar{display:grid;grid-template-columns:minmax(0,1fr) 220px;gap:12px;align-items:center;font-size:13.5px}
.bar b{display:block;width:var(--w);min-width:28px;background:var(--accent);color:#fff;border-radius:4px;padding:3px 8px;font-variant-numeric:tabular-nums}
.say{display:flex;gap:12px;align-items:flex-start;margin:16px 0 4px;padding:12px 16px;border-radius:8px;
background:var(--say-bg);border:1px solid var(--say-line)}
.say span{font-family:var(--head);font-weight:600;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--say);
padding-top:2px;flex:none}
.say p{margin:0;font-size:14.5px;max-width:none}
.script ol{padding-left:22px}.script li{margin:9px 0;max-width:none}
.script{border-color:var(--say-line);background:var(--say-bg)}
video{width:100%;display:block;border-radius:6px;border:1px solid var(--line);background:#000}
.vids{margin-top:14px}
.res{border-top:1px solid var(--line);padding-top:8px;margin-top:26px}
.res .meta{margin-bottom:12px}
table.heat td.ok{background:rgba(31,160,90,var(--a))}
table.heat td.bad{background:rgba(226,120,20,var(--a))}
table.heat td{min-width:4.2em}
.ok-k{background:rgba(31,160,90,.45);padding:0 6px;border-radius:3px}
.bad-k{background:rgba(226,120,20,.45);padding:0 6px;border-radius:3px}
table.n3 td:nth-child(2),table.n3 td:nth-child(3),table.n3 th:nth-child(2),table.n3 th:nth-child(3){text-align:left!important;white-space:normal}
table.design td:first-child{font-weight:600;min-width:9em}
table.design td:nth-child(4){color:var(--muted);font-size:13px}
table.design td{width:auto}
table.studygrid{font-size:12.5px}
table.studygrid td:first-child{font-weight:600;min-width:7.5em}
table.studygrid th,table.studygrid td{padding:8px 7px}
.ar{color:var(--muted);padding:0 2px}
.maps{display:grid;grid-template-columns:1fr;gap:10px;margin:6px 0;max-width:380px}
.seatmap{width:100%;height:auto;display:block}
.sm-t{font-size:12px;font-weight:600;fill:var(--ink)}
.sm-l{font-size:10px;fill:var(--muted)}
.sm-board{fill:var(--muted);opacity:.5}
.sm-occ{fill:var(--accent)}
.sm-emp{fill:none;stroke:var(--muted);stroke-width:1;stroke-dasharray:3 2;opacity:.8}
.legend{font-size:12.5px;color:var(--muted);margin:4px 0 0}
.sw{display:inline-block;width:14px;height:10px;border-radius:2px;vertical-align:-1px;margin-right:3px}
.sw.occ{background:var(--accent)}.sw.emp{border:1px dashed var(--muted)}
ul.tight,ol.tight{padding-left:20px;margin:6px 0 10px}ul.tight li,ol.tight li{margin:5px 0;max-width:none}
.t15{grid-template-columns:repeat(4,1fr);margin:8px 0 18px}
details.gl{margin:10px 0}details.gl summary{cursor:pointer;color:var(--accent);font-weight:600;font-size:14px}
h5{font-size:13px;margin:8px 0 4px;color:var(--muted);font-weight:600}
@media (max-width:760px){.t15{grid-template-columns:1fr 1fr}.maps{grid-template-columns:1fr}}
.callout{border-left:3px solid var(--accent);background:var(--accent-soft);padding:12px 16px;border-radius:0 6px 6px 0;max-width:none;margin-top:16px}
ul,ol{margin:0;padding-left:22px}li{margin:6px 0;max-width:80ch}
footer{font-size:12.5px;color:var(--muted);padding:6px 4px}
@media (max-width:820px){.tiles,.rules{grid-template-columns:1fr 1fr}.g5{grid-template-columns:repeat(3,1fr)}.two,.g2{grid-template-columns:1fr}.bar{grid-template-columns:1fr}}
@media print{body{background:#fff}section{break-inside:avoid-page}}
"""

if __name__ == "__main__":
    main()
