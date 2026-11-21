"""Report section 5.1: experiment v4 (realistic students). Used by scripts/make_report.py."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = [("frame", "Frame-level (basic detector)"), ("ahmad", "Ahmad &amp; Refik rule (published)"),
         ("temporal", "Temporal only"), ("procta", "<b>PROCTA</b>")]
ROLES = [("phone_knees", "Phone between the knees, 40-70 s"), ("phone_quick", "Two quick phone checks, 8-14 s"),
         ("cheat_sheet", "Cheat sheet under the hand"), ("peek_neighbour", "Peeks at the neighbour's paper"),
         ("paper_pass", "Passes a paper")]
OUTCOMES = [("alert", "Picked up: alert to the invigilator"),
            ("context", "Dismissed: the exam context explains it (calculator, desk object, clock, invigilator)"),
            ("not_repeated", "Dismissed: one head turn, not repeated"),
            ("too_short", "Dismissed: too short"), ("weak", "Dismissed: weak or unsteady detection")]
GROUPS = [("cheating", "Cheating"), ("lookalike", "Look-alike behaviour (honest)"),
          ("everyday", "Everyday movement (honest)"), ("nothing", "Only writing (honest)")]


def section(table, say, o3, run_dir="results/sim_exp4", tune_dir="results/sim_exp4_tune"):
    p = ROOT / run_dir / "summary.json"
    if not p.exists():
        return ""
    s4 = json.loads(p.read_text(encoding="utf-8"))
    o4, c4 = s4["overall"], s4["overall"]["_candidates"]
    n_ex = o4["procta"]["exams"]
    tune = json.loads((ROOT / tune_dir / "tuning_v4.json").read_text(encoding="utf-8"))
    pr, fr = o4["procta"], o4["frame"]
    mins = c4["minutes"]

    def ci(o):
        return f'{o["caught_ci95"][0] * 100:.0f}-{o["caught_ci95"][1] * 100:.0f} %'

    v3_min = {r: o3[r]["false_alerts"] / (o3[r]["exams"] * 3.0) for r, _ in RULES}      # v3 exams: 3 min
    main = table(["Rule", "Cheaters caught", "95 % CI", "False alerts / min (v3 &rarr; <b>v4</b>)", "False alerts / exam",
                  "Innocent look-alike students flagged", "Precision", "Median delay"],
                 [[n, f'{o4[r]["caught"]}/{o4[r]["incidents"]}', ci(o4[r]),
                   f'{v3_min[r]:,.2f} <span class="ar">&rarr;</span> <b>{o4[r]["false_per_min"]:,.2f}</b>',
                   f'{o4[r]["false_per_exam"]:,.1f}', f'{o4[r]["innocents_flagged"]}/{o4[r]["innocents"]}',
                   f'{o4[r]["precision"]:.2f}', f'{o4[r]["median_delay_s"]:.0f} s'] for r, n in RULES], "num", hl_row=3)
    roles = table(["Cheating behaviour (" + str(n_ex) + " each)"] + [n for _, n in RULES],
                  [[n] + [f'{o4[r]["per_role"].get(k, {}).get("caught", 0)}' for r, _ in RULES] for k, n in ROLES], "num", hl=4)
    oc = c4["outcome"]
    n = c4["n"]
    saw = table(["PROCTA's decision", "Candidates", "Share"],
                [[name, f'{oc.get(k, 0):,}', f'{100 * oc.get(k, 0) / max(1, n):.1f} %'] for k, name in OUTCOMES], "num")
    grp = []
    for k, name in GROUPS:
        v = c4["by_group"].get(k, {})
        tot, up = sum(v.values()), v.get("alert", 0)
        grp.append([name, f"{tot:,}", f"{up:,}", f"{tot - up:,}", f"{100 * up / max(1, tot):.1f} %"])
    by_who = table(["The student was really ...", "Candidates PROCTA saw", "Picked up", "Dismissed", "Picked-up share"],
                   grp, "num")
    labs = sorted(c4["by_label"].items(), key=lambda kv: -sum(kv[1].values()))
    look = [(k, v) for k, v in labs if k.startswith(("lookalike", "everyday"))][:12]
    top = table(["Honest behaviour", "Candidates", "Picked up (false alert)", "Context", "Too short", "Weak", "Not repeated"],
                [[k.split(": ", 1)[1].replace("_", " "), sum(v.values()), v.get("alert", 0), v.get("context", 0),
                  v.get("too_short", 0), v.get("weak", 0), v.get("not_repeated", 0)] for k, v in look], "num")
    ch = c4["by_group"].get("cheating", {})
    ch_tot, ch_up = sum(ch.values()), ch.get("alert", 0)
    hon = {k: sum(c4["by_group"].get(g, {}).get(k, 0) for g in ("lookalike", "everyday", "nothing")) for k, _ in OUTCOMES}
    hon_tot = sum(hon.values())
    best = tune["chosen"]
    tune_t = table(["Head-down hold", "Must be repeated", "Cheaters caught (tuning)", "False alerts (tuning)"],
                   [[f'{r["hold_s"]:.1f} s' + (" <b>(chosen)</b>" if r == best else ""), "yes" if r["repeat"] else "no",
                     f'{r["caught"]}/{r["incidents"]}', r["false"]] for r in tune["table"]], "num")
    tiles = (
        '<div class="tiles t15">'
        f'<div class="tile"><span class="k">PROCTA false alerts per minute</span><span class="v">{pr["false_per_min"]:.2f}</span>'
        f'<span class="s">frame-level: {fr["false_per_min"]:,.0f} per minute</span></div>'
        f'<div class="tile"><span class="k">Candidates PROCTA saw</span><span class="v">{n / mins:.0f} / min</span>'
        f'<span class="s">{n:,} in {mins:.0f} exam minutes</span></div>'
        f'<div class="tile"><span class="k">Honest candidates dismissed</span><span class="v">{100 * (hon_tot - hon["alert"]) / max(1, hon_tot):.2f} %</span>'
        f'<span class="s">{hon["alert"]} of {hon_tot:,} became an alert</span></div>'
        f'<div class="tile"><span class="k">Cheaters caught by PROCTA</span><span class="v">{pr["caught"]}/{pr["incidents"]}</span>'
        f'<span class="s">95 % CI {ci(pr)}</span></div>'
        '</div>')
    changes = table(["", "Experiment v3", "Experiment v4"], [
        ["Exam", "180 s, 30 students", "240 s, 30 students"],
        ["How students move", "Same speed for everyone", "Each student has their own pace and temperament; eased movement, breathing; hoodies, jackets, sweaters, hair styles, glasses"],
        ["Everyday behaviour", "About once every 50 s per student, 8 kinds", "About once every <b>15 s</b> per student, <b>17 kinds</b>: readjusting the chair, looking up to think, leaning in to read, rubbing the eyes, drinking, turning the page, leaning back, pausing the pen, glances, ..."],
        ["Cheaters (5 per exam)", "Phone in the lap, head turns, peeks, paper pass", "<b>Subtle</b>: phone between the knees with nervous glances; two quick phone checks; a cheat sheet under the hand; short peeks; a paper pass"],
        ["Honest look-alikes", "6 per exam (12 in look-alike exams)", "<b>16</b> per exam (up to 24): 3 restless students who look around a lot, 2 borrow a pen, calculators, hands in the lap, single looks, clock looks, a hand-in"],
        ["Scripted events", "About 136 per exam", "About 368 per exam; every student is busy"],
        ["Detector", "Phone, head turn, exchange", "+ head bowed down at the lap"]], "")
    return f"""
<div class="res"><h3>5.1 Main experiment: realistic students (v4)</h3>
<p class="meta">Simulation &middot; {n_ex} new test exams of 240 s (seeds 201-220: 5 easy, 5 look-alike, 5 hard, 5 mixed) &middot; 30 students, every one of them busy &middot; 5 subtle cheaters and 16-24 honest look-alikes per exam &middot; head-down setting chosen on 4 separate tuning exams &middot; all four rules on the same robot frames</p>
<div class="two"><div>
<h4>Why this test</h4>
<ul class="tight">
<li><b>The v3 students were too easy to read.</b> Real cheaters are not obvious: a phone is held between the knees, a cheat sheet sits under the hand, and the student looks around nervously in between.</li>
<li><b>Real students are never still.</b> They readjust the chair, look up to think, lean in to read, rub their eyes, drink and look around. Each of these is a chance for a false alert.</li>
<li><b>Two new measures.</b> <i>False alerts per minute</i>, comparable across exam lengths, and <i>what PROCTA saw</i>: every suspicious-looking moment the robot observed, and whether PROCTA passed it on or dismissed it.</li>
</ul></div><div><h4>What changed from v3</h4>{changes}</div></div>
<h4>The result in four numbers</h4>
{tiles}
<h4>All four rules, v4 test exams</h4>
{main}
{say(f"In the realistic exams every student is busy all the time. Frame-level raises about {fr['false_per_min']:,.0f} false alerts per minute. PROCTA raises {pr['false_per_min']:.2f} per minute, flags {pr['innocents_flagged']} of {pr['innocents']} innocent look-alike students and catches {pr['caught']} of {pr['incidents']} cheaters.")}
<h4>What PROCTA saw, and what it did with it</h4>
<p class="note">A <i>candidate</i> is one stretch of detections of one student and one behaviour (for example, a "phone" detected for 0.8 s, or a head bowed for 4 s). This is everything the robot noticed. PROCTA either passes it on as an alert or dismisses it, and the log says why.</p>
<div class="two"><div>{saw}</div><div>{by_who}</div></div>
<p class="note">On cheaters, PROCTA passed on {ch_up} of {ch_tot} candidates ({100 * ch_up / max(1, ch_tot):.0f} %); on honest students {hon['alert']} of {hon_tot:,} ({100 * hon['alert'] / max(1, hon_tot):.2f} %).</p>
<h4>The honest behaviours PROCTA saw most often</h4>
{top}
<h4>What it means</h4>
<ol class="tight">
<li><b>Realistic behaviour breaks the basic detector completely.</b> Frame-level raises {fr['false_per_min']:,.0f} false alerts per minute and flags all {fr['innocents_flagged']} innocent look-alike students. It "catches" {fr['caught']} % of cheaters, but it gives an honest student who only writes a phone alert in {100 * fr['chance_hit_rate']:.0f} % of all 20-second windows, so most of those catches are luck.</li>
<li><b>PROCTA stays usable for an invigilator.</b> {pr['false_per_min']:.2f} false alerts per minute for the whole hall (about one every {1 / max(pr['false_per_min'], 1e-9):.0f} minutes), precision {pr['precision']:.2f}. Of the {hon_tot:,} honest moments the robot noticed, {hon['alert']} became an alert.</li>
<li><b>PROCTA catches more than in v3 ({pr['caught']} vs {o3['procta']['caught']} of 100).</b> The new head-down cue finds the phone between the knees ({pr['per_role']['phone_knees']['caught']} of 20) even though the desk hides the phone. Short and quiet behaviour is still missed: cheat sheets {pr['per_role']['cheat_sheet']['caught']} of 20 (each look lasts 1-3 s, under the 3 s hold) and paper passes {pr['per_role']['paper_pass']['caught']} of 20.</li>
<li><b>Restless honest students are PROCTA's main false-alert source.</b> {pr['innocent_roles_flagged'].get('nervous_looker', 0)} of 60 students who look around a lot were flagged; together they cause {pr['false_causes'].get('innocent nervous_looker', 0)} of PROCTA's {pr['false_alerts']} false alerts. From head direction alone, repeated looking around looks like repeated peeking. The phone shows these as "behaviour for review", and the invigilator decides.</li>
<li><b>Higher false alerts per minute than v3 is expected.</b> PROCTA went from {v3_min['procta']:.2f} to {pr['false_per_min']:.2f} per minute because the exams contain far more honest behaviour that resembles cheating (twice as many scripted events per minute, 2.4 times as many look-alike students).</li>
</ol>
<h4>Limits of this test</h4>
<ul class="tight">
<li>It is a simulation: the students are animated, and the detector's errors are modelled, not measured.</li>
<li>Candidates are matched to what the student was doing by time and seat. A few alerts on a cheater between two scripted rounds are counted as "only writing".</li>
<li>The head-down setting was chosen on 4 tuning exams. The test exams were run once, after it was frozen.</li>
<li>These results use a phone hold of 1.5 s. Since then a phone is flagged after 0.5 s (chosen on the tuning exams, where 0.25-1.5 s all gave the same result). Replaying the test exams' logged frames with 0.5 s gives 35 of 100 cheaters, the same 28 false alerts and the same 26 innocents flagged. A one-frame trigger would give 685 false alerts.</li>
<li>One robot: in the hard exams (cheaters in the back rows, dim light) PROCTA caught {s4['per_category']['hard']['procta']['caught']} of 25.</li>
</ul>
<div class="two"><div><h4>Caught per cheating behaviour</h4>{roles}</div>
<div><h4>Tuning the head-down cue (4 tuning exams, never tested on)</h4>{tune_t}
<p class="note">A bowed head is common in an exam (reading, writing). The setting was chosen by replaying the tuning exams' camera frames: the most cheaters caught, with a false alert costing half a missed cheater. The replay reproduced the runs' alerts exactly.</p></div></div>
</div>
"""
