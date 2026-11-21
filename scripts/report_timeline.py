"""Report section "Work by week": what was built, which runs were done, what they showed and what changed because
of them; plus the simulation versions side by side. Every number comes from a results file (named in the text)."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _o(d):
    return json.loads((ROOT / "results" / d / "summary.json").read_text(encoding="utf-8"))["overall"]


def week(n, dates, title, built, runs, learned, extra=""):
    li = lambda xs: "".join(f"<li>{x}</li>" for x in xs)
    return f"""
<div class="wk" id="week{n.split('-')[0].strip()}">
<div class="wkhead"><span class="wkn">Week {n}</span><span class="wkd">{dates}</span><h3>{title}</h3></div>
<div class="wkbody">
<div><h4>Built</h4><ul class="tight">{li(built)}</ul></div>
<div><h4>Runs and results</h4>{runs}</div>
<div class="learn"><h4>What it showed &rarr; what changed</h4><ul class="tight">{li(learned)}</ul></div>
{extra}
</div></div>"""


def section(table, v3_block, n15_block):
    v1, v2, v3, n15, v4 = _o("sim_exp"), _o("sim_exp_v2"), _o("sim_exp3"), _o("sim_exp3_n15"), _o("sim_exp4")

    def pm(o, r, mins):
        return o[r]["false_alerts"] / (o[r]["exams"] * mins)

    w12 = week("1-2", "to 12 Oct", "A first pipeline on a webcam, and the rule tested alone",
               ["Live pipeline: YOLOv8n (phone) + YOLOv8n-pose + ByteTrack tracking",
                "Baselines: <b>B0 frame-level</b> (alert on any frame) and <b>B1 3-second rule</b>",
                "<b>PROCTA temporal</b>: episodes that tolerate short drop-outs, a confidence level, an evidence image",
                "Head-turn alert, a persistent alert log and a review dashboard"],
               "<p><b>Webcam sessions</b> (4-10 Oct, 5 sessions, 39 alerts, no ground truth): 41 % of alerts (16 of 39) "
               "repeated the same person and event within 20 s; one phone gave alerts for two people at once.</p>"
               "<p><b>Detector-noise simulation</b> (20 &times; 10-min sessions, known truth; <code>results/simulation</code>):</p>"
               + table(["Missed frames", "Rule", "Recall", "False alarms / min", "Alerts per real event"], [
                   ["10 %", "B0 frame-level", "1.00", "1.41", "6.64"],
                   ["10 %", "B1 3-s rule", "0.94", "0.12", "2.62"],
                   ["10 %", "<b>PROCTA temporal</b>", "0.98", "<b>0.12</b>", "<b>1.27</b>"],
                   ["30 %", "B1 3-s rule", "<b>0.42</b>", "0.14", "1.35"],
                   ["30 %", "<b>PROCTA temporal</b>", "<b>0.97</b>", "0.15", "1.51"]], "num n2"),
               ["The 3-second rule is brittle: one flicker splits an episode, and recall collapses when the detector misses frames (0.42).",
                "&rarr; PROCTA's temporal rule keeps recall at 0.97 with 12&times; fewer false alarms than frame-level, and about one alert per real event."])

    w35 = week("3-5", "13-25 Oct", "Towards a robot and a real exam room",
               ["Robot observation route (where the robot stands and looks)",
                "Evidence clips for every alert",
                "<b>Event consolidation</b>: repeated detections of one student become one alert",
                "<b>Exam context</b>: calculators, clock looks and hand-ins to the invigilator are allowed, not alerts"],
               "<p>Live and replay sessions for debugging and demos (<code>results/live_*</code>); no measurements in these weeks.</p>",
               ["Duplicate alerts from the webcam sessions &rarr; consolidation (one alert per student and episode).",
                "Allowed behaviour looked like cheating &rarr; the exam-context layer, the 'contextual' part of the research question."])

    w6 = week("6", "26 Oct-1 Nov", "Test_1: a real six-person exam recording",
              ["Identity by seat (F1-F3, B1-B3)", "YOLO-World + CLIP to tell a phone from a calculator",
               "New events: head down at the lap (<code>looking_down</code>) and passing material (<code>material_exchange</code>)",
               "Labelling tool, replay controls, week-6 progress report"],
              "<p><b>Test_1</b> (4 min 31 s, 6 students, phone camera at the front; <code>results/test_1</code>): alerts an "
              "invigilator would have to open:</p>"
              + table(["Rule", "Alerts", "Per minute"], [["B0 frame-level", "908", "201"], ["B1 3-s rule", "63", "13.9"],
                                                       ["<b>PROCTA temporal</b>", "<b>26</b>", "5.8"], ["PROCTA + context", "26", "5.8"]], "num n2")
              + "<p class=\"note\">With the old detector (YOLOv8n) frame-level gave 1,675 alerts and PROCTA 29, and pencil cases and a "
                "calculator were called a phone; YOLO-World + CLIP gave one phone alert, and it was correct. 13 cases checked by eye: "
                "4 correct, 3 false from the old detector, 1 plausible and 3 likely false exchanges, 1 two-second phone use not "
                "alerted (by design), 1 writing posture correctly not alerted.</p>",
              ["Temporal analysis cut the review load 35&times; on real video (908 &rarr; 26).",
               "Context added nothing on this video, and there is no ground truth yet, and thresholds were adjusted on it "
               "&rarr; a controlled setting with known truth was needed: the robot simulation."])

    w7 = week("7", "2-8 Nov", "The robot simulation and the first experiments",
              ["Webots exam hall with a Unitree G1 and 30 students; perception as a noise model calibrated on the robot "
               "camera (YOLO found 0 of 7 behaviours on simulated people)",
               "Seeded exams with automatic ground truth; robot patrol and <b>active re-observation</b> (walk beside a student to check)",
               "<b>Repeat rule</b>: a head turn alerts only when the same student is flagged twice within 60 s",
               "Scenario editor, demo video; then the experiment redesign: one robot run, every rule on the same frames"],
              "<p><b>Robot conditions</b> (3 Nov, 5 exams, 50 cheating events; <code>results/sim_eval</code>):</p>"
              + table(["Condition", "Robot", "Caught", "False alerts / hour", "Precision"], [
                  ["A frame-level", "stands at the front", "42/50", "699", "0.52"],
                  ["B PROCTA temporal", "stands at the front", "9/50", "18", "0.60"],
                  ["<b>C PROCTA temporal</b>", "<b>walks to check</b>", "<b>16/50</b>", "<b>12</b>", "<b>0.80</b>"]], "num n2")
              + "<p><b>Experiment v1</b> (7 Nov, 20 exams of 120 s, 4 cheaters, phones hidden in the lap; <code>results/sim_exp</code>) and "
                "<b>v2</b> (8 Nov, same exams with open desks; <code>results/sim_exp_v2</code>):</p>"
              + table(["Run", "Rule", "Cheaters caught", "False alerts / exam", "Innocents flagged"], [
                  ["v1", "Frame-level", f'{v1["frame"]["caught"]}/80', f'{v1["frame"]["false_per_exam"]:,.0f}', f'{v1["frame"]["innocents_flagged"]}/150'],
                  ["v1", "<b>PROCTA</b>", f'{v1["procta"]["caught"]}/80', f'{v1["procta"]["false_per_exam"]:.1f}', f'{v1["procta"]["innocents_flagged"]}/150'],
                  ["v2", "Frame-level", f'{v2["frame"]["caught"]}/80', f'{v2["frame"]["false_per_exam"]:,.0f}', f'{v2["frame"]["innocents_flagged"]}/150'],
                  ["v2", "<b>PROCTA</b>", f'{v2["procta"]["caught"]}/80', f'{v2["procta"]["false_per_exam"]:.2f}', f'{v2["procta"]["innocents_flagged"]}/150']], "num n2"),
              ["Walking beside a student catches more (16 instead of 9 of 50) with the best precision.",
               "The robot strategy had been improved while looking at the test exams &rarr; from v3 on, settings are chosen "
               "only on separate tuning exams.",
               "A hidden phone is only visible from beside the student &rarr; the robot walks over when hands go below the desk."])

    w8 = week("8", "9-15 Nov", "Real datasets, the literature, and realistic exams (v3)",
              ["Evaluation on two published datasets: Hussein et al. (2022) classroom clips and the Mendeley head-pose set",
               "Evidence review of 11 studies; the experiment's numbers tied to them",
               "<b>Experiment v3</b>: 180 s exams, everyday movements for every student, a fifth cheater (3 short peeks), "
               "a robot that changes viewpoint, the published Ahmad &amp; Refik rule as a second baseline",
               "Editable number of students; report generator"],
              "<p><b>Real data:</b> Hussein classroom clips: false alerts on clips with nothing to flag 20 &rarr; 0. Mendeley: the "
              "head-turn signal has precision 1.00 and recall 0.90 on 15,048 labelled frames.</p>"
              "<p><b>Experiment v3</b> (20 exams, 5 cheaters, 150 innocent look-alikes; <code>results/sim_exp3</code>) and the same exams "
              "with <b>15 students</b> (<code>results/sim_exp3_n15</code>):</p>"
              + table(["Run", "Rule", "Cheaters caught", "False alerts / exam", "Innocents flagged", "Precision"], [
                  ["v3", "Frame-level", f'{v3["frame"]["caught"]}/100', f'{v3["frame"]["false_per_exam"]:,.0f}', f'{v3["frame"]["innocents_flagged"]}/150', f'{v3["frame"]["precision"]:.2f}'],
                  ["v3", "Ahmad &amp; Refik", f'{v3["ahmad"]["caught"]}/100', f'{v3["ahmad"]["false_per_exam"]:.1f}', f'{v3["ahmad"]["innocents_flagged"]}/150', f'{v3["ahmad"]["precision"]:.2f}'],
                  ["v3", "<b>PROCTA</b>", f'{v3["procta"]["caught"]}/100', f'{v3["procta"]["false_per_exam"]:.2f}', f'{v3["procta"]["innocents_flagged"]}/150', f'{v3["procta"]["precision"]:.2f}'],
                  ["15 students", "Frame-level", f'{n15["frame"]["caught"]}/100', f'{n15["frame"]["false_per_exam"]:,.0f}', f'{n15["frame"]["innocents_flagged"]}/136', f'{n15["frame"]["precision"]:.2f}'],
                  ["15 students", "<b>PROCTA</b>", f'{n15["procta"]["caught"]}/100', f'{n15["procta"]["false_per_exam"]:.2f}', f'{n15["procta"]["innocents_flagged"]}/136', f'{n15["procta"]["precision"]:.2f}']], "num n2"),
              ["PROCTA stays precise when everyone fidgets, and is not tuned to one class size.",
               "Recall is low (15 of 100): 76 of the 85 misses were never or only briefly seen by the one robot.",
               "Supervisor feedback: the cheating is too obvious and the students too robotic &rarr; v4."],
              f'<details class="more"><summary>Experiment v3 in full</summary>{v3_block}</details>'
              f'<details class="more"><summary>15 students instead of 30, in full</summary>{n15_block}</details>')

    w9 = week("9", "16-22 Nov", "Realistic students (v4), the phone app, the main experiment",
              ["<b>Phone dashboard</b> for the invigilator: scan a QR code, get alerts only with 3 frames, tap OK / Ignore; "
               "a new QR code pops up for every run",
               "<b>Realistic students</b>: hoodies, jackets, sweaters; own pace and temperament; subtle cheating (phone between "
               "the knees, cheat sheet, short peeks); 17 everyday behaviours about every 15 s; new false-alarm sources "
               "(restless students, borrowing a pen)",
               "<b>Head-down cue</b>; <b>candidate log</b> (everything PROCTA saw, and why it was picked up or dismissed); "
               "false alerts per minute; a replay tool for tuning on logged frames",
               "Editor: a new activity replaces what overlaps it; a phone is flagged after 0.5 s"],
              "<p><b>Tuning</b> (4 tuning exams; <code>results/sim_exp4_tune</code>): head down for 3 s, no repeat needed, "
              "caught 8 of 20 instead of 6 with the first guess, at the same 3 false alerts.</p>"
              "<p><b>Main experiment v4</b> (20 test exams, run once; <code>results/sim_exp4</code>): see the final results, section 9.1.</p>"
              "<p><b>Demo exam</b> (video): 3 of 5 cheaters caught, 0 false alerts, 9 of 9 look-alikes ignored.</p>"
              + ("<p><b>Experiment v5</b> (22 Nov, 20 exams, run once): the same exams much busier - 8 cheaters, 21 look-alikes "
                 "each, an everyday movement every 10 s - with every setting frozen; results in section 11.2.</p>"
                 if (ROOT / "results/sim_exp5/summary.json").exists() else ""),
              ["The head-down cue finds the phone between the knees that the desk hides.",
               "Restless honest students cause most of PROCTA's false alerts; cheat sheets (1-3 s looks) are mostly missed.",
               "A one-frame phone trigger would flag most honest students &rarr; 0.5 s, chosen on the tuning exams."])

    rows = [
        ["v1 &middot; 7 Nov", "20 &times; 120 s; 4 cheaters; phones in the lap", f'{v1["procta"]["caught"]}/80', f'{pm(v1, "procta", 2):.2f}',
         f'{v1["procta"]["innocents_flagged"]}/150', f'{pm(v1, "frame", 2):,.0f}'],
        ["v2 &middot; 8 Nov", "v1 with open desks", f'{v2["procta"]["caught"]}/80', f'{pm(v2, "procta", 2):.2f}',
         f'{v2["procta"]["innocents_flagged"]}/150', f'{pm(v2, "frame", 2):,.0f}'],
        ["v3 &middot; 15 Nov", "180 s; 5 cheaters; everyone fidgets; tuning exams separate", f'{v3["procta"]["caught"]}/100', f'{pm(v3, "procta", 3):.2f}',
         f'{v3["procta"]["innocents_flagged"]}/150', f'{pm(v3, "frame", 3):,.0f}'],
        ["v3, 15 students", "same exams, half the class", f'{n15["procta"]["caught"]}/100', f'{pm(n15, "procta", 3):.2f}',
         f'{n15["procta"]["innocents_flagged"]}/136', f'{pm(n15, "frame", 3):,.0f}'],
        ["<b>v4 &middot; 21 Nov</b>", "<b>240 s; subtle cheating; everyone busy; 16-24 look-alikes</b>", f'<b>{v4["procta"]["caught"]}/100</b>',
         f'<b>{pm(v4, "procta", 4):.2f}</b>', f'<b>{v4["procta"]["innocents_flagged"]}/360</b>', f'<b>{pm(v4, "frame", 4):,.0f}</b>']]
    if (ROOT / "results/sim_exp5/summary.json").exists():           # v5: the busier exam (added when it has run)
        v5 = _o("sim_exp5")
        rows.append(["v5 &middot; 22 Nov", "v4, much busier: 8 cheaters, 21 look-alikes repeating, movement every 10 s; nothing re-tuned",
                     f'{v5["procta"]["caught"]}/{v5["procta"]["incidents"]}', f'{pm(v5, "procta", 4):.2f}',
                     f'{v5["procta"]["innocents_flagged"]}/{v5["procta"]["innocents"]}', f'{pm(v5, "frame", 4):,.0f}'])
    progress = table(["Simulation version", "What made it harder", "PROCTA: cheaters caught", "PROCTA: false alerts / min",
                      "PROCTA: innocents flagged", "Frame-level: false alerts / min"], rows, "num n2")

    return f"""
<section id="weeks"><h2>1. Work by week</h2>
<p>What was built each week, which runs were done, what they showed, and what changed because of them. Weeks are counted as in the
earlier progress reports. Every number comes from the results file named next to it.</p>
<nav class="wknav">{''.join(f'<a href="#week{k}">Week {k}</a>' for k in ("1", "3", "6", "7", "8", "9"))}</nav>
{w12}{w35}{w6}{w7}{w8}{w9}
<h3>Improvement over time: every simulation version</h3>
<p>Each version made the exam harder, so the columns are not a straight line of progress: they show that PROCTA kept false alerts
low while the task got harder, and that recall rose with the head-down cue in v4. False alerts are per exam minute for the whole hall,
so exams of different length compare.</p>
{progress}
<p class="note">Before v1 (3 Nov) the robot conditions were compared per hour: frame-level 699 false alerts per hour (11.7 per minute),
PROCTA with the walking robot 12 per hour (0.2 per minute).</p>
</section>"""


CSS = """
.wknav{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 4px}
.wknav a{font-size:13px;font-weight:600;color:var(--accent);text-decoration:none;border:1px solid var(--line);border-radius:999px;padding:4px 12px}
.wk{border:1px solid var(--line);border-radius:10px;margin:18px 0;overflow:hidden}
.wkhead{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 14px;padding:12px 16px;background:var(--bg);border-bottom:1px solid var(--line)}
.wkn{font-family:var(--head);font-weight:600;color:var(--accent);font-size:15px}
.wkd{font-size:13px;color:var(--muted)}
.wkhead h3{font-size:17px;flex-basis:100%;margin:0}
.wkbody{padding:6px 16px 14px}
.wkbody h4{font-size:12.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);margin:14px 0 4px}
.wkbody p{margin:6px 0}
.learn{border-left:3px solid var(--good);padding-left:12px;margin-top:8px}
details.more{margin-top:12px;border:1px solid var(--line);border-radius:8px;padding:8px 12px}
details.more summary{cursor:pointer;font-weight:600;font-size:14px;color:var(--accent)}
details.talk summary{cursor:pointer;font-family:var(--head);font-weight:600;font-size:18px}
nav.toc{display:flex;flex-wrap:wrap;gap:8px 18px;font-size:14px}
nav.toc a{color:var(--accent);text-decoration:none;font-weight:600}
"""
