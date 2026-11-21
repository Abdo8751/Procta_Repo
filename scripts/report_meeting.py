"""Report parts for the thesis meeting (the supervisor's four points): checklist, implementation and demo,
experimental design core, pilot studies and adjustments, plan. Used by scripts/make_report.py."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parts(table, say, video):
    s4 = json.loads((ROOT / "results/sim_exp4/summary.json").read_text(encoding="utf-8"))["overall"]
    tune = json.loads((ROOT / "results/sim_exp4_tune/tuning_v4.json").read_text(encoding="utf-8"))
    pr, fr, c4 = s4["procta"], s4["frame"], s4["_candidates"]
    best = tune["chosen"]
    first = next(r for r in tune["table"] if r["hold_s"] == 2.0 and r["repeat"])

    checklist = f"""
<section class="check" id="checklist"><h2>For this meeting: the four points</h2>
<div class="cards4">
<a class="ck" href="#impl"><span class="n">1</span><b>Completed implementation, working demo</b>
<span>Full pipeline on a Unitree G1 in Webots, phone dashboard for the invigilator, 106 automated tests. Demo video and live demo in section 2.</span><i>Done &rarr; section 2</i></a>
<a class="ck" href="#design"><span class="n">2</span><b>Final experimental design</b>
<span>Research questions, 4 decision rules on the same frames, 20 realistic test exams + 3 real-video datasets, 7 metrics.</span><i>Done &rarr; sections 3-6</i></a>
<a class="ck" href="#weeks"><span class="n">3</span><b>Pilot studies, preliminary results, adjustments</b>
<span>6 pilots, each changed the design. Main simulation run: PROCTA {pr['caught']}/100 cheaters at {pr['false_per_min']:.2f} false alerts per minute; frame-level {fr['false_per_min']:,.0f}.</span><i>Done &rarr; sections 1, 7, 9</i></a>
<a class="ck" href="#plan"><span class="n">4</span><b>Plan for the remaining weeks</b>
<span>6 weeks: real-video ground truth and a review study by week 3, full draft in week 5, submission in week 6.</span><i>&rarr; section 8</i></a>
</div></section>"""

    impl = f"""
<section id="impl"><h2>2. The system today: implementation and working demo</h2>
<p><b>What PROCTA is.</b> Not a new detector: a verification layer on top of a standard detector (YOLOv8 objects + pose), running on a
walking humanoid robot. It decides which detections become an alert, and every alert carries evidence an invigilator can check.</p>
<h3>From camera frame to the invigilator's decision</h3>
<div class="pipe">
<div><b>1 Robot camera</b><span>Unitree G1 head camera; looks from several viewpoints, walks beside a student to check the lap</span></div>
<div><b>2 Detect</b><span>YOLOv8 objects + pose; each detection assigned to a seat</span></div>
<div><b>3 Confirm over time</b><span>A behaviour must last and be steady: phone 0.5 s (flagged almost at once), paper 1 s, head turn 3 s, head down 3 s</span></div>
<div class="pc"><b>4 Exam context</b><span>Allowed things are not alerts: calculator, desk objects, clock, hand-in to the invigilator</span></div>
<div class="pc"><b>5 Repeat rule</b><span>One head turn is not an alert: 2 turns in 60 s, or 3 short peeks in 30 s</span></div>
<div><b>6 Evidence alert</b><span>3 frames, seat, reason and confidence on the invigilator's phone</span></div>
</div>
<p class="note">Steps 4 and 5 (blue) are PROCTA's contribution. Steps 1-3 and 6 make it usable on a robot and by a person.</p>
<h3>What is implemented</h3>
{table(["Part", "What it does", "Status"], [
        ["Decision pipeline", "Temporal confirmation, exam context, repeat rule, short-peek counter, head-down cue, one alert per student and episode", "done, tested"],
        ["Robot behaviour", "Overview viewpoints; turns to look at a doubtful student; walks beside a student when hands go below the desk; re-routes around a blocked aisle", "done (simulation)"],
        ["Simulated exam hall", "Webots hall to UK exam rules, 30 students in hoodies, jackets, sweaters; each with own pace and temperament; subtle cheating; 17 everyday behaviours", "done"],
        ["Scenario editor", "Click a student, pick a behaviour, press Run; number of students 2-30", "done"],
        ["Phone dashboard", "Every Run pops up a new QR code; the invigilator's phone gets alerts only, with 3 frames; OK / Ignore; decisions and their time are logged", "done"],
        ["Real video", "Same pipeline on recorded or live camera video (own recording, webcam)", "done"],
        ["Evaluation tools", "Experiment generator, batch runner, scoring, tuning replay, this report; 106 automated tests", "done"]], "n2")}
<h3>The demo: a realistic exam, every decision captioned</h3>
<div class="wide">{video("../sim_video_v4/procta_demo_final.mp4", "Video (4.5 min): one realistic exam, 30 students, 5 subtle cheaters, 9 honest look-alikes, 349 everyday movements. Left: the robot's camera with PROCTA's boxes and confirmation bars. Right: the hall. Bottom: every scripted event with its outcome.")}</div>
{table(["Video time", "What happens", "PROCTA"], [
        ["0:23", "R2S5 bows the head over a phone between the knees", "<b>alert: head down</b>, 6 s after it began"],
        ["0:39", "The robot walks beside R2S5 and sees the phone itself", "<b>alert: phone</b> (same student, still cheating)"],
        ["0:37 - 1:37", "R3S2 reads a cheat sheet under the hand, 1-3 s at a time", "missed: each look is too short"],
        ["1:11", "R3S4 borrows a pen from R3S3", "ignored (correct)"],
        ["1:36", "R1S3 peeks at the neighbour's paper, again and again", "<b>alert: head turn</b>"],
        ["2:25", "R4S4 bows the head over a phone between the knees", "<b>alert: head down</b>"],
        ["whole exam", "R2S2 and R4S6 look around a lot (honest)", "ignored (correct)"],
        ["4:10", "Closing card", "3 of 5 caught, 0 false alerts, 9 of 9 look-alikes ignored; frame-level: 2,242 false alerts"]], "n2")}
<h3>Live demo (on request)</h3>
<ol class="steps">
<li>Open the scenario editor, load <code>demo_v4.json</code>, choose condition P, press <b>Run</b>.</li>
<li>A window with a <b>new QR code</b> pops up for this run. Scan it with the phone (same Wi-Fi as the laptop).</li>
<li>Webots starts; the robot patrols. Each PROCTA alert appears on the phone with 3 frames: tap <b>OK</b> or <b>Ignore</b>.</li>
</ol>
{say("This is the finished system. A robot watches a realistic exam; PROCTA decides what becomes an alert, and the invigilator's phone gets only those alerts, with evidence. In this exam it caught 3 of 5 cheaters with no false alert; the basic detector raised over 2,000 false alerts on the same frames.")}
</section>"""

    design_core = f"""
<h3>Research questions</h3>
<div class="rqmain"><b>Main question.</b> Can temporal confirmation, exam context and consolidation of repeated detections reduce false alerts
while keeping useful recall, compared with simple frame-level detection?</div>
<div class="two">
<div class="rq"><b>RQ1, detection.</b> Which exam-room events (phone use, material exchange, head direction) can be detected precisely enough to
support an invigilator without too many false alarms?</div>
<div class="rq"><b>RQ2, review effort.</b> Does evidence-rich, confidence-aware alerting reduce the invigilator's review effort while the human
keeps the decision?</div></div>
<h3>Test scenarios</h3>
{table(["Dataset", "Role", "What it tests", "Size"], [
        ["<b>Webots exam hall, v4</b>", "<b>main experiment</b>", "Robot patrol; subtle cheating; every student busy", "20 test + 4 tuning exams of 240 s, 30 students"],
        ["Hussein et al. (2022)", "real video", "Real classroom, camera ~3 m in front", "18 test clips"],
        ["Mendeley cheating scenarios", "real video", "Head direction on real faces", "15,048 frames, 60 clips"],
        ["Own recording, Test_1", "real video", "Real exam room, 6 students", "4.5 min"]], "n2")}
<p class="note">Each simulated exam: 5 subtle cheaters (phone between the knees, two quick phone checks, a cheat sheet, peeks at a neighbour,
a paper pass), 16-24 honest look-alikes, and an everyday movement by every student about every 15 s. Four conditions, 5 exams each:
easy (front rows), look-alikes (twice as many), hard (back rows, dimmed light, invigilator walking), mixed (+ a bag blocking an aisle).
Seeds 1-4 for tuning, 201-220 for testing.</p>
<h3>Evaluation metrics</h3>
{table(["Metric", "Definition", "Answers"], [
        ["Cheaters caught (recall)", "Cheating students with at least one correct alert, with a 95 % Wilson interval", "RQ1"],
        ["False alerts per minute", "Alerts that match no cheating, per exam minute for the whole hall (new)", "RQ1, main"],
        ["Innocents flagged", "Honest look-alike students with at least one alert", "RQ1"],
        ["Precision, delay", "True alerts / all alerts; time from the start of cheating to the first alert", "RQ1"],
        ["Chance hit", "How often an honest student who only writes gets a phone alert anyway (control for recall)", "RQ1"],
        ["What PROCTA saw", "Every candidate the robot noticed, and why it was picked up or dismissed (new)", "main (context)"],
        ["Review effort", "OK / Ignore share and seconds per decision on the phone, frame-level vs PROCTA", "RQ2"]], "n2")}"""

    tune_rows = [[f'{r["hold_s"]:.1f} s', "yes" if r["repeat"] else "no", f'{r["caught"]} of {r["incidents"]}', r["false"]]
                 for r in tune["table"] if r["hold_s"] in (1.0, 2.0, 3.0, 5.0)]
    pilots = f"""
<section id="pilots"><h2>7. Pilot studies and the adjustments they caused</h2>
<p>Each pilot answered one question and changed the design before the main experiment. The main experiment (section 9.1) was then run
once, with every setting frozen.</p>
{table(["Pilot", "Question", "What it showed", "Adjustment made"], [
        ["Webcam sessions", "Does the pipeline run end to end?", "Yes, live on a laptop", "3 s persistence rule as the first baseline"],
        ["Detector-noise simulation", "Does a temporal rule help with known truth?", "False alarms down 12-40x", "Gap tolerance; confidence-aware episodes"],
        ["Own recording, Test_1", "Does it hold on real video?", "908 frame-level alerts vs 26", "Repeat rule: one head turn is not an alert"],
        ["Webots v1-v3", "Does it work on a walking robot?", "Hidden phones missed; everyday movements cause false alerts", "Robot checks from beside the student; context rules; short-peek counter"],
        ["15 instead of 30 students", "Is it tuned to one class size?", "PROCTA stable; frame-level worse per student", "None needed: settings kept"],
        ["<b>v4 tuning exams</b>", "Do realistic students change the picture?", "Cheaters too obvious and students too robotic in v3", "Realistic students; new head-down cue, tuned (below)"]], "n2")}
<div class="two"><div>
<h3>Tuning the head-down cue (4 tuning exams only)</h3>
{table(["Head-down hold", "Must be repeated", "Cheaters caught", "False alerts"], tune_rows, "num")}
<p class="note">Chosen: {best['hold_s']:.0f} s, no repeat needed: {best['caught']} of 20 cheaters instead of {first['caught']} with the first guess
(2 s + repeat), with the same {best['false']} false alerts. Chosen by replaying the tuning exams' logged camera frames; the replay reproduced the
runs' alerts exactly.</p></div>
<div><h3>Rules kept fixed before testing</h3>
<ul class="tight">
<li>Settings frozen on tuning exams (seeds 1-4); test exams (201-220) run once, with their own seat decks.</li>
<li>Paper 1 s, head turn 3 s, minimum confidence 0.45 (v3 tuning); head down 3 s and phone 0.5 s (v4 tuning: any phone hold of 0.25-1.5 s gave the same result, 8 of 20 caught and 3 false alerts; a single frame gave 125 false alerts).</li>
<li>Scoring fixed in advance: a head-down alert counts for a phone or cheat-sheet cheater; further alerts on a student who is still cheating are not false alerts.</li>
<li>The weakness found in testing (restless honest students, section 9.1) is reported, not tuned away on the test exams.</li>
</ul></div></div>
{say("Every pilot changed something. The real recording gave the repeat rule; the robot pilots gave the walk beside the student and the context rules; your feedback that the cheating was too obvious gave the realistic students and the head-down cue, which I tuned on separate exams before running the test exams once.")}
</section>"""

    plan = f"""
<section id="plan"><h2>8. Plan for the remaining six weeks</h2>
<p>The simulation experiment is complete. What remains: ground truth for the real videos, the review-effort study for RQ2, analysis and writing.
Submission assumed about 6 weeks from now.</p>
{table(["Week", "Experiments and analysis", "Writing", "Milestone"], [
        ["1 &middot; 23-29 Nov", "Label Test_1 (two annotators); record Test_2 with the frozen settings", "Background, related work", "Real-video ground truth"],
        ["2 &middot; 30 Nov-6 Dec", "Score Test_1 and Test_2; final runs on Hussein and Mendeley", "System chapter", "All detection results final"],
        ["3 &middot; 7-13 Dec", "Review study on the phone: frame-level vs PROCTA alerts, [3-5] reviewers", "Experimental design chapter", "RQ2 data collected"],
        ["4 &middot; 14-20 Dec", "Statistics, error analysis, figures", "Results chapter", "Results drafted"],
        ["5 &middot; 21-27 Dec", "Fill gaps found in the draft", "Discussion, limitations, conclusion, abstract", "<b>Full draft to supervisor</b>"],
        ["6 &middot; 28 Dec-3 Jan", "-", "Revise after feedback, proofread", "<b>Submission</b>"]], "n2")}
<h3>Questions for the supervisor</h3>
<ol class="tight">
<li><b>Main experiment.</b> Is the 20-exam realistic simulation accepted as the main experiment, with the real videos as secondary evidence?</li>
<li><b>Real robot.</b> Is a run on the physical Unitree G1 expected, or is it future work?</li>
<li><b>Review study.</b> How many reviewers are enough for RQ2, and can lab members take part?</li>
</ol>
<h3>Not in the plan (future work)</h3>
<ul class="tight">
<li>A stronger phone detector (YOLO-World + CLIP) and a second camera for coverage: most misses were never seen.</li>
<li>Per-student head calibration (as Ahmad &amp; Refik), so thresholds carry over between rooms.</li>
<li>Staged mock exams of 30-40 min and long recordings for false alerts per hour.</li>
</ul></section>"""

    script = f"""
<section class="script"><details class="talk"><summary>What to say (about 3 minutes)</summary><ol>
<li><b>Question.</b> "Can temporal and contextual analysis make exam-room alerts reliable, compared with a basic detector that alerts on every frame?"</li>
<li><b>Implementation.</b> "It is finished: a verification layer on YOLOv8 and pose, on a walking robot in Webots, with a phone app for the invigilator. Here is a realistic exam with every decision captioned."</li>
<li><b>Design.</b> "Four rules see exactly the same robot frames: frame-level, the published Ahmad &amp; Refik rule, temporal only, and PROCTA. The main experiment is 20 realistic exams with 30 busy students, 5 subtle cheaters and up to 24 honest look-alikes; three real-video datasets back it up."</li>
<li><b>Pilots.</b> "Six pilots shaped the design; the last one made the students realistic and added a head-down cue, tuned on separate exams."</li>
<li><b>Main result.</b> "Frame-level raises {fr['false_per_min']:,.0f} false alerts per minute and flags all {fr['innocents_flagged']} innocent look-alikes. PROCTA: {pr['false_per_min']:.2f} per minute, {pr['innocents_flagged']} innocents, and {pr['caught']} of 100 cheaters, up from 15 before the head-down cue."</li>
<li><b>What PROCTA saw.</b> "The robot noticed {c4['n'] / c4['minutes']:.0f} candidates a minute; PROCTA passed on 0.4 %. Context and duration explain 96 % of the dismissals."</li>
<li><b>Weak points, said openly.</b> "Cheat sheets are missed, because each look lasts 1-3 s. Restless honest students cause most of PROCTA's false alerts: looking around looks like peeking."</li>
<li><b>Plan.</b> "Real-video ground truth and a review study on the phone by week 3, full draft in week 5, submission in week 6."</li>
</ol></details></section>"""

    tiles = f"""
<section class="tiles">
<div class="tile"><span class="k">False alerts per minute, 20 realistic exams</span><span class="v">{fr['false_per_min']:,.0f} <i>&rarr;</i> {pr['false_per_min']:.2f}</span><span class="s">frame-level vs PROCTA, same frames</span></div>
<div class="tile"><span class="k">Innocent look-alike students flagged</span><span class="v">{fr['innocents_flagged']} <i>&rarr;</i> {pr['innocents_flagged']}</span><span class="s">of {pr['innocents']}, same frames</span></div>
<div class="tile"><span class="k">False alerts on real classroom clips with nothing to flag</span><span class="v">20 <i>&rarr;</i> 0</span><span class="s">Hussein dataset, test students</span></div>
<div class="tile"><span class="k">Alerts on our own exam recording</span><span class="v">908 <i>&rarr;</i> 26</span><span class="s">Test_1, 4.5 min, 6 students</span></div>
</section>"""
    return {"checklist": checklist, "impl": impl, "design_core": design_core, "pilots": pilots, "plan": plan,
            "script": script, "tiles": tiles}


CSS = """
.check{background:var(--paper)}
.cards4{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:14px}
.ck{display:flex;flex-direction:column;gap:6px;border:1px solid var(--line);border-radius:8px;padding:14px 14px 12px;color:var(--ink);text-decoration:none}
.ck:hover{border-color:var(--accent)}
.ck .n{font-family:var(--head);font-size:22px;font-weight:600;color:var(--accent)}
.ck b{font-size:14.5px;line-height:1.3}
.ck span{font-size:13px;color:var(--muted);line-height:1.45}
.ck i{font-style:normal;font-size:12.5px;font-weight:600;color:var(--good);margin-top:auto}
.pipe{display:grid;grid-template-columns:repeat(6,1fr);gap:8px;margin:12px 0 4px}
.pipe>div{border:1px solid var(--line);border-radius:8px;padding:10px 11px;display:flex;flex-direction:column;gap:4px;position:relative}
.pipe>div b{font-size:13.5px}
.pipe>div span{font-size:12.5px;color:var(--muted);line-height:1.4}
.pipe .pc{border-color:var(--accent);background:var(--accent-soft)}
.rqmain{border:1px solid var(--accent);background:var(--accent-soft);border-radius:8px;padding:12px 16px;margin:10px 0 12px;font-size:15.5px}
.rq{border:1px solid var(--line);border-radius:8px;padding:12px 14px;font-size:14px}
ol.steps li{margin:6px 0}
@media (max-width:820px){.cards4{grid-template-columns:1fr 1fr}.pipe{grid-template-columns:1fr 1fr}}
@media (max-width:520px){.cards4,.pipe{grid-template-columns:1fr}}
"""
