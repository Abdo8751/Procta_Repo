"""Report section 12 (the very end): what to say in the meeting, and short answers to likely questions.
Numbers come from results/all_results.json, so they always match section 11."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def section():
    d = json.loads((ROOT / "results/all_results.json").read_text(encoding="utf-8"))
    v4 = {r["key"]: r for r in d["simulation"][0]["rows"]}
    pr, fl, te = v4["procta"], v4["frame"], v4["temporal"]
    rep = d["simulation"][1]["rows"][0]
    demo = {r["key"]: r for r in d["simulation"][2]["rows"]}
    v3 = {r["key"]: r for r in d["simulation"][4]["rows"]}
    unseen = pr["cheaters"] - pr["seen"]
    v5 = {r["key"]: r for r in d["v5"]["rows"]} if d.get("v5") else None

    def part(title, time, items):
        lis = "".join(f"<li>{x}</li>" for x in items)
        return f'<div class="talkpart"><h3>{title} <span class="tm">{time}</span></h3><ul class="tight">{lis}</ul></div>'

    script = (
        part("Opening", "20 s", [
            "“My question is whether temporal and contextual analysis makes exam-room alerts reliable, compared with a basic "
            "detector that alerts on every frame. I’ll cover the four points you asked for: the finished system with a demo, the final "
            "experimental design, the pilot studies and what I changed, and the plan.”"])
        + part("1. Implementation and demo", "1.5 min", [
            "“PROCTA is not a new detector. It sits on top of YOLOv8 and pose, on a Unitree G1 robot in Webots, and decides which "
            "detections become an alert. A behaviour must last; allowed things never alert; one head turn is not an alert.”",
            "Play the video (section 2). At <b>0:23</b>: “head bowed over a phone between the knees, flagged after 6 s”. At "
            "<b>0:39</b>: “the robot walks over and sees the phone itself”. At <b>1:36</b>: “repeated peeks flagged”. Pen "
            "borrowing and the restless students: “honest, ignored”.",
            f"Closing card: “{demo['procta']['caught']} of 5 caught, 0 false alerts; the basic detector raised "
            f"{demo['frame']['false']:,} false alerts on the same frames.”",
            "“The invigilator follows it on the phone: every run shows a new QR code; alerts arrive with three frames; OK or Ignore; "
            "every decision and its time is logged.”"])
        + part("2. Experimental design", "1 min", [
            "“Four rules see exactly the same robot frames: frame-level, the published Ahmad &amp; Refik rule, temporal only, and "
            "PROCTA. Any difference comes from the rule alone.”",
            "“Main experiment: 20 realistic 4-minute exams, 30 students, all busy, 5 subtle cheaters and 16 to 24 honest look-alikes "
            "each. Three real-video datasets back it up.”",
            "“Metrics: recall, precision, F1, accuracy, alerts and false alerts per hour, cheaters caught within the robot’s view, "
            "and everything PROCTA saw and why it dismissed it. Settings are chosen on 4 separate tuning exams; the test exams run once.”"])
        + part("3. Pilot studies and preliminary results", "2 min", [
            "“Every pilot changed the design: the noise simulation gave the temporal rule; my recording gave one alert per episode "
            "and the repeat rule; the robot pilots made the robot walk over to check; your feedback gave realistic students and the "
            "head-down cue.”",
            f"“On the 20 realistic exams the basic detector raises {fl['false_per_hour']:,.0f} false alerts an hour, with precision "
            f"{fl['precision']:.2f}. PROCTA raises {pr['false_per_hour']:.0f} an hour for the whole hall, precision {pr['precision']:.2f}, "
            f"recall {pr['recall']:.2f}, and the best F1 of all rules: {pr['f1']:.2f}.”",
            f"“The robot saw {pr['seen']} of the {pr['cheaters']} cheaters while they cheated, so coverage explains only {unseen} misses. "
            f"Of those it saw, PROCTA caught {pr['caught_seen']} ({pr['caught_seen'] / pr['seen']:.0%}). The rest were in view but the "
            "cheating itself was hidden: a phone between the knees, a slip under the hand.”",
            "“On real video false alerts drop too: from 20 to 0 on classroom clips with nothing to flag, and from 908 to 26 alerts on my "
            "own recording.”",
        ] + ([
            f"“I then made the exam much busier without re-tuning anything: 8 cheaters, every other student an honest look-alike, "
            f"a movement every 10 seconds. PROCTA’s false alerts stayed low, {v5['procta']['false_per_hour']:.0f} an hour, precision "
            f"{v5['procta']['precision']:.2f}, {v5['procta']['innocents_flagged']} of {v5['procta']['innocents']} honest look-alikes flagged; "
            f"recall fell to {v5['procta']['recall']:.2f}, because one robot checks fewer of 8 cheaters closely.”"] if v5 else []) + [
            "“Weak points, openly: cheat sheets are mostly missed (each look lasts 1 to 3 s), and restless honest students cause most "
            "of PROCTA’s false alerts, because looking around looks like peeking.”"])
        + part("4. Plan", "45 s", [
            "“The simulation experiment is done. Weeks 1–2: ground truth for my recordings, a second recording with frozen "
            "settings, final real-video results. Week 3: a review study on the phone, frame-level versus PROCTA. Weeks 4–5: analysis and "
            "a full draft. Week 6: revision and submission. I write alongside from week 1.”"])
        + part("Close with three questions", "", [
            "“Do you accept the 20-exam realistic simulation as the main experiment, with the real videos as secondary evidence?”",
            "“Is a run on the physical robot expected, or is it future work?”",
            "“How many reviewers are enough for the review study, and can lab members take part?”"]))

    qa = [
        ("Why is recall only " + f"{pr['recall']:.2f}?",
         f"The robot saw {pr['seen']} of {pr['cheaters']} cheaters, so coverage explains {unseen} misses. Most others were in view but "
         "the behaviour was hidden from the robot’s angle (phone below the desk, short glances at a slip). The next step is the "
         "detector and the viewing angle, not the decision rule."),
        ("Isn’t frame-level better? It catches " + f"{fl['caught']} of 100.",
         f"Mostly by chance: it gives an honest student who only writes a phone alert in 64 % of all 20-second windows. Its precision "
         f"is {fl['precision']:.2f} and it raises {fl['false_per_hour']:,.0f} false alerts an hour."),
        ("Temporal only has fewer false alerts. Why PROCTA?",
         f"Temporal only: {te['false_per_hour']:.0f} false alerts an hour but {te['caught']} cheaters caught; PROCTA: "
         f"{pr['false_per_hour']:.0f} an hour and {pr['caught']} caught. PROCTA has the higher F1 ({pr['f1']:.2f} vs {te['f1']:.2f})."),
        ("Accuracy is only " + f"{pr['accuracy']:.2f}. Isn’t that low?",
         "4 of 5 students are honest, so a rule that never alerts already scores about 0.82. That is why recall, precision, F1 and "
         "false alerts per hour are the main measures."),
        ("Did you tune on the test data?",
         "No. Since v3 every setting is chosen on 4 separate tuning exams and the test exams run once. In week 7 the robot strategy was "
         "improved while looking at results; that is why the process changed."),
        ("Why not flag a phone instantly?",
         f"On a single frame, a pencil case or calculator read as a phone would flag 266 of 360 honest students. Half a second gives "
         f"the same false alerts and one more catch ({rep['caught']} of 100), chosen on the tuning exams."),
        ("It is a simulation. How real is it?",
         "The simulation tests the decision rules and the robot; the detector’s errors are modelled. That is why the false-alert "
         "result is also checked on real classroom clips and my own recording."),
        ("What changed from the earlier results?",
         f"The exams became much harder (v3 → v4: subtle cheating, everyone busy, 2.4× as many look-alikes). PROCTA’s recall "
         f"rose from {v3['procta']['recall']:.2f} to {pr['recall']:.2f} with the head-down cue; false alerts rose from "
         f"{v3['procta']['false_per_hour']:.0f} to {pr['false_per_hour']:.0f} an hour, mostly from restless honest students."),
    ] + ([("Does it hold in a busier room?",
           f"Yes for false alerts: in v5 (8 cheaters, 21 look-alikes per exam, nothing re-tuned) PROCTA raised "
           f"{v5['procta']['false_per_hour']:.0f} false alerts an hour with precision {v5['procta']['precision']:.2f}. Recall dropped to "
           f"{v5['procta']['recall']:.2f}: the robot detected {v5['procta']['detected']} of {v5['procta']['cheaters']} cheaters but could "
           f"confirm only {v5['procta']['caught_detected']}, because it cannot check 8 at once.")] if v5 else [])
    qa_html = "".join(f'<div class="qa"><b>{q}</b><p>{a}</p></div>' for q, a in qa)
    return f"""
<section id="talk"><h2>12. For the meeting: what to say</h2>
<p>About 6 minutes, in the order of the four points. The numbers match section 11.</p>
{script}
<h3>Likely questions, short answers</h3>
{qa_html}
<p class="note">Still to fill in before the meeting: the number of reviewers in the plan (shown as [3-5]).</p>
</section>"""


CSS = """
.talkpart{border-left:3px solid var(--say);background:var(--say-bg);border-radius:0 8px 8px 0;padding:10px 16px 6px;margin:12px 0}
.talkpart h3{font-size:16px;margin:0 0 4px}
.talkpart .tm{font-family:var(--font);font-size:12.5px;font-weight:500;color:var(--muted);margin-left:6px}
.talkpart li{margin:6px 0;max-width:none}
.qa{border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin:10px 0}
.qa b{font-size:14.5px}.qa p{margin:4px 0 0;color:var(--ink);font-size:14px;max-width:none}
"""
