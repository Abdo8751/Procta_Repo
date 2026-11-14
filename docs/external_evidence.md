# PROCTA: external datasets and published studies

*Living report, started 15 Nov 2026. One section is added for every dataset tested and every study read.*

## Why this report exists

Until now PROCTA was only tested on data we produced ourselves: a detector-noise simulation, one recorded exam
(Test_1) and the Webots exam hall. The supervisors asked for two things:

1. **Test the algorithm on datasets recorded by other researchers**, each with its own score.
2. **Base the design of our experiment on published studies**: how many students, how often and how long
   students cheat, lighting, camera position, and so on.

This report collects both. Each dataset section says what the dataset is, what part of PROCTA it can test, how
it was tested, the metrics, and the limits. Each study section says what the authors did, what numbers we can
take from it for our own experiment, and how PROCTA goes beyond it.

The supervisor's request for the next meeting, and where each item is answered:

| Requested | Where |
|---|---|
| For each dataset: event coverage, annotations, viewpoint, access, suitability | [Dataset suitability](#dataset-suitability-and-selection) |
| Gaps needing staged mock-exam recordings, incl. normal actions that could trigger false alerts | [Staged mock-exam recordings](#gaps-that-need-staged-mock-exam-recordings) |
| Comparison of the closest existing methods and the gap | [Closest methods](#comparison-of-the-closest-existing-methods) |
| Dataset suitability table and justified selection | [Dataset suitability](#dataset-suitability-and-selection) |
| Working demonstration, basic detector vs proposed method | demo exam + video (`docs/meeting_demo.md`, section 5) |
| Event precision and recall, false alerts per hour, duplicates, delay | [Preliminary results](#preliminary-results-in-the-requested-metrics) |

## Overview

| # | Source | Type | What it gives PROCTA | Status |
|---|---|---|---|---|
| D1 | Cheating Scenario Dataset in Online Exam (Mendeley Data) | dataset | external test of the head-direction module | **tested** |
| D2 | Student cheating in paper-based exams (Hussein et al., 2022) | dataset | real classroom, two students, phone / exchange / looking / cheat sheet / normal | **tested** |
| S1 | Ahmad & Refik (2022), "No Chit Chat!", Frontiers in Robotics and AI | study | robot invigilator setup, peeking rule, cheating rates, false-warning count | **read** |
| S2 | Mubin et al. (2020), "Can a robot invigilator prevent cheating?", AI & Society | study | group exam with a robot, how long students look at a neighbour's paper, copying rate, annotation method | **read** |
| S3 | Alaoui Mrani et al. (2026), "Cheatomaly", Frontiers in Big Data | study + dataset | mix of cheating types in real classroom video, failure cases, a classroom dataset with time intervals | **read**; dataset on request |
| S4 | Keerthana et al. (2026), AI-based online exam proctoring, IJCOPE | study | a "basic detector" from the literature (same YOLOv8n), per-alert precision / recall, causes of false positives | **read** |
| S5 | Atoum et al., "Automated Online Exam Proctoring" (OEP), IEEE Trans. Multimedia | study + dataset | temporal-window detection, false alarms per cheat-free minute, human-proctor comparison, the public OEP dataset | **read**; dataset public |
| S6-S11 | Six further papers from the literature-review sheet (2 reviews, 4 systems) | studies | evaluation gap in the field; S11 uses the same YOLOv8n-pose head-direction approach in an exam hall | **summarised** (from the sheet) |

---

## Comparison of the closest existing methods

| | S1 Ahmad & Refik 2022 | S2 Mubin et al. 2020 | S3 Cheatomaly 2026 | S4 Keerthana et al. 2026 | S5 Atoum et al. (OEP) | **PROCTA** |
|---|---|---|---|---|---|---|
| Setting | lab, 2 students at one table | lab, 4 students in a row | real classrooms (public videos) | online exam, 1 student per webcam | online exam, 1 student, 24 subjects | exam hall, 30 students |
| Observer | Nao + fixed webcam | passive Nao + hidden phone camera | fixed surveillance cameras | the student's webcam | webcam + camera on glasses + microphone | **mobile humanoid robot** that walks to check |
| Behaviours | peeking, talking | (measured by hand) peeking, talking, copying | phone, under-table, cheat sheet, looking around, passing papers | face absent, extra person, head turn, phone, tab switch | reading notes, talking to a person, internet, phone call, phone use | phone (hidden in the lap), material exchange, head direction |
| Detection | MediaPipe head pose, speech recognition | none | ViT features + weakly supervised ranking | MediaPipe, PnP head pose, YOLOv8n phone | six components (face, text, speech, window, gaze, phone) | YOLOv8 detection + pose |
| Decision rule | 3 peeks of 1 s → warning | - | anomaly score, no decision | every frame (each 2 s) above a threshold → alert; 5 warnings → session terminated | 5 s sliding window → features → SVM; threshold on the score | temporal confirmation + exam context + one alert per student |
| Look-alikes handled | no | - | no (named as main error source) | no (named as false-positive sources) | partly (screen vs printed text; other sounds vs speech) | yes: calculator, desk objects, clock, invigilator hand-over, single look |
| Detection accuracy reported | no | no | PR-AUC / ROC-AUC (ranking) | precision / recall / F1 per alert type | per segment and **per cheating instance** | **event precision / recall, false alerts per hour, duplicates, delay** |
| False alerts over time | no (3 noticed by watching) | no | no | no (only counts) | **yes: 0.2 per cheat-free minute (12 / h)** at 80 % instance recall | yes |
| Decision maker | robot warns the student | - | - | system terminates the session | suggests human inspection of high scores | **a human invigilator** reviews the evidence |

**The gap PROCTA addresses.** Robot-invigilator studies (S1, S2) measure whether a robot *deters* cheating, never
how *reliably it detects* it. Vision systems (S3, S4) report frame or clip accuracy, but not how many false
alerts an invigilator would receive per hour, and they handle look-alikes not at all. The one exception, the OEP
system (S5), reports false alarms per minute, but for a single online test taker with a camera on their glasses,
not for a classroom. Two of them name exactly
what PROCTA adds as the open problem: S3 concludes that *context* is the central challenge, and S4 lists
"temporal smoothing and contextual analysis" as the fix for its false positives (reading movements, calculators
taken for phones). PROCTA is the temporal + contextual verification layer, on a mobile robot, measured in the
units an invigilator experiences.

---

## D1. Cheating Scenario Dataset in Online Exam (Mendeley Data)

Source: Mendeley Data, https://data.mendeley.com/datasets/mjrfmvsh7d/1 (licence CC BY 4.0). *[Add the authors
and year from the Mendeley page for the citation.]*

### What the dataset is

| Property | Value |
|---|---|
| Setting | online exam: one person in front of a webcam, close to the camera |
| Subjects | 3 |
| Footage | 60 scenario clips, 15,051 frames (1280 × 720), consecutive frames from webcam video |
| Labels | one bounding-box label file per frame (YOLO format), 13 classes in 3 groups: head pose (5), eyes (6), mouth (2) |
| Design | every combination of 5 head poses × 6 eye states × 2 mouth states; **one combination per clip**, held for the whole clip |
| Frame rate | not published (we assume 30 fps; it only affects the per-clip result) |

The class names are not included in the download. From the images: class 3 = facing the screen, 1 = head down,
2 = head up, 0 and 4 = head turned sideways (one per side).

### What it can and cannot test

| PROCTA event | Covered? |
|---|---|
| E3 head direction ("looking at a neighbour") | **yes**: head turned sideways vs facing the screen, looking up or down |
| E1 phone use | no |
| E2 material exchange | no |
| Eye gaze, lip movement | in the dataset, but not part of PROCTA (we use head direction only, as agreed) |

Because each clip holds one pose, the dataset has no on/off changes inside a clip. It can test **the head-direction
signal** and whether the temporal rule fires on a clip, but not the start and end times of events.

### How it was tested

* **Detector:** YOLOv8n-pose (the model PROCTA uses), image size 416, no training or fine-tuning.
* **Head-turn signal:** the same rule as in the PROCTA pipeline: yaw = (nose x − midpoint of the eyes) / eye
  distance; "turned" when |yaw| ≥ 0.25; one eye hidden (profile) also counts as turned.
* **Per frame:** the signal is compared with the labelled head pose. Positive = head turned sideways; negatives =
  facing the screen, head up, head down.
* **Per clip:** frame-level rule (alert on every turned frame) vs PROCTA's temporal rule (turned in ≥ 60 % of the
  frames over ≥ 3 s).
* Script: `scripts/eval_mendeley_headpose.py`; results: `results/eval/mendeley/summary.md`.

### Results

**Per frame** (15,048 frames with a head label):

| Precision | Recall | Accuracy | True positives | False positives | False negatives | True negatives |
|---|---|---|---|---|---|---|
| **1.00** | **0.90** | **0.96** | 5,739 | 0 | 618 | 8,691 |

| Labelled head pose | Frames | Signal says "turned" | No face found |
|---|---|---|---|
| turned, side A | 2,948 | 90 % | 0 % |
| turned, side B | 3,409 | 91 % | 0 % |
| facing the screen | 3,662 | 0 % | 0 % |
| head up | 2,498 | 0 % | 0 % |
| head down | 2,531 | 0 % | 0 % |

**Per clip:**

| Clips | Number | Frame-level: clips with an alert | PROCTA temporal rule: clips with an alert |
|---|---|---|---|
| head turned sideways | 24 | 24 | 19 |
| not turned (screen, up, down) | 36 | 0 | 0 |

The 5 turned clips without a PROCTA alert are all shorter than 3 s (7, 11, 43, 52 and 56 frames). A turn
shorter than 3 s is treated as a glance and is not alerted, by design.

### What this shows

* The head-direction signal PROCTA uses works on independent footage: it never called a head "turned" when it was
  not (precision 1.00), and it found 90 % of the turned frames.
* Looking up or down, which is normal while writing or thinking, is never mistaken for a sideways turn.
* The temporal rule alerts every sustained turn (≥ 3 s) and nothing else.

### Limits

* Online-exam webcam: one face, about 1 m from the camera. A classroom seen by a robot is harder (smaller faces,
  more people, occlusion).
* Only head direction; no phone or exchange events.
* One pose per clip: there are no detector errors for the temporal rule to filter, so frame-level and PROCTA both
  have 0 false alerts here. **This dataset cannot show PROCTA's main benefit (fewer false alerts)**; it shows that
  the head-direction signal it builds on is sound.
* 3 subjects; frame rate not published.

---

## D2. Student cheating in paper-based exams (Hussein et al., 2022, Hashemite University)

Source: the dataset of Hussein et al. (2022), "Advances in contextual action recognition: automatic cheating
detection using machine learning techniques", *Data* 7:122 (cited by S3), as downloaded (folder
`Dataset_cheating`, with a README). The `train2014` / `captions` folders in the same download are the general
MS-COCO image set and are not used.

### What the dataset is

| Property | Value |
|---|---|
| Setting | **real classroom**, paper exam; two students side by side, camera ~3 m in front (Canon 70D) |
| Footage | 37 clips, 5-14 s each (5.8 min in total), 1920 × 1080, 24 fps |
| Subjects | 8 (4 female, 4 male), in pairs (1-2, 3-4, 5-6, 7-8) |
| Classes (from the README order and the images) | c1 using a phone, c2 exchanging exam papers, c3 looking at a neighbour's paper, c4 using a cheat sheet, c5 not cheating |
| Labels | one class per clip, in the file name, with the subject(s) who cheat (odd = left student, even = right) |
| Access | downloaded (Kaggle) |

### What it can and cannot test

| PROCTA event | Covered? |
|---|---|
| E1 phone | **yes** (c1, 13 clips; phones held low or under the desk) |
| E2 material exchange | **yes** (c2, 4 clips) |
| E3 head direction | **yes** (c3, 8 clips; each clip shows **one** look) |
| False alerts | **yes**: c5 not cheating (4 clips) and c4 cheat sheet (8 clips; not a PROCTA event, so every E1-E3 alert there is false) |
| Start / end times | **no**: the label covers the whole clip, so delay is measured from the start of the clip |

### How it was tested

* **Detector:** YOLOv8n-pose + YOLOv8n (COCO), no training; every 2nd frame (12 frames/s).
* **Students:** each tracked person is assigned to the left or right seat by position.
* **Rules compared on the same detections:** B0 frame-level; B1 3-s persistence; B1 + consolidation; the temporal
  rule with the robot experiment's frozen settings (phone 1.5 s, paper 1 s, head turn 3 s, mean confidence ≥ 0.45);
  and the live PROCTA rule, which alerts only when a student is flagged twice.
* **Split by participant, as required:** the only tuned value, the head-turn threshold, was chosen on subjects 1-4
  (best E3 F1: 0.12; the Test_1 value 0.25 detected no look at all in this camera view) and then used once on
  subjects 5-8. Results without tuning (0.25) are reported for all 37 clips.
* Matching as in "Preliminary results": same student and event, alert overlapping the clip (± 2 s).
* Scripts: `scripts/eval_hussein.py`, `scripts/hussein_clip.py`; tables: `results/eval/hussein/`.

### Results (test subjects 5-8, 18 clips, 2.9 min)

| Rule | Alerts | Correct | Duplicates | False | Event precision | Event recall | Median delay |
|---|---|---|---|---|---|---|---|
| B0 frame-level | 107 | 12 | 40 | 55 | 0.11 | **0.86** (12 / 14) | 3.6 s |
| B1 3-s persistence | 7 | 2 | 0 | 5 | 0.29 | 0.14 (2 / 14) | 6.8 s |
| B1 + consolidation | 10 | 4 | 0 | 6 | 0.40 | 0.29 (4 / 14) | 6.8 s |
| Temporal, robot-experiment settings | 9 | 4 | 0 | 5 | **0.44** | 0.29 (4 / 14) | 6.1 s |
| PROCTA live (two flags needed) | 1 | 0 | 0 | 1 | - | 0.00 | - |

Per class (test clips; cheating classes: clips where the right event fired on the right student; c4 / c5: number
of false alerts):

| Class | Clips | Frame-level | Temporal (robot settings) | PROCTA live |
|---|---|---|---|---|
| c1 phone | 6 | 5 | 1 | 0 |
| c2 exchange | 2 | 1 | 0 | 0 |
| c3 looking | 4 | 4 | 3 | 0 |
| c4 cheat sheet (false alerts) | 4 | 15 | **0** | 0 |
| c5 not cheating (false alerts) | 2 | 5 | **0** | 0 |

Untuned (head-turn threshold 0.25), all 37 clips: frame-level recall 0.72 with precision 0.17; temporal recall
0.07, precision 0.50. False alerts per hour are not quoted as a headline: 2.9 minutes of footage is far too short.

### What this shows, and why

* **The false-alert result holds on independent, real classroom footage.** On the clips with no PROCTA event
  (cheat sheet, not cheating) the frame-level rule raised 20 false alerts; the temporal rule raised none. Every
  frame-level hit on a cheating clip came with 3 duplicate alerts on average.
* **Recall collapses, for two clear reasons:**
  1. **The phone detector flickers at 3 m.** While a phone is used, YOLOv8n (COCO) sees it in only part of the
     frames, often well under half (phones are small, held low, partly covered by the hand). The temporal rule needs ≥ 60 % of the
     frames, so it treats the phone as a glitch. This is a **detector** limit, not a rule limit: Test_1 showed that
     YOLO-World + CLIP finds phones far more reliably.
  2. **Each clip shows one short behaviour.** A look at the neighbour lasts ~3 s, about the confirmation time, and
     happens once. The live PROCTA rule deliberately waits for a second flag, so on single-behaviour clips it can
     never alert (by design: "a single glance must never be an alert"). Real exams are long; these clips are not.
* **The head-turn threshold does not transfer between rooms:** 0.25 (set on Test_1) missed every look here; 0.12
  (tuned on other subjects) works. Thresholds must be set per viewpoint, or calibrated per student (as S1 does).
* **Look-alikes seen in the clips:** a student resting the head on a hand reads as "head turned"; a cap hides the
  eyes and breaks the head-direction signal.

### Explainer clip

`results/eval/hussein/clips/v_c3_s7_explained.mp4` (test subject 7, "looking at the neighbour's paper", half
speed). Top: the video with pose, each student's head yaw, and the signal when it is on. Bottom: per student, the
label, the raw signal, frame-level alerts (orange) and the temporal rule's alert (blue). Frame-level raises 4 alerts
for one look; the temporal rule raises 1, at 5.3 s, once the look has lasted. The clip shows real people, so it is
kept on this computer and not in the repository.

---

## S1. Ahmad & Refik (2022): "No Chit Chat!" A warning from a physical versus virtual robot invigilator

Ahmad, M. I., & Refik, R. (2022). *Front. Robot. AI* 9:908013. doi:10.3389/frobt.2022.908013. Code:
https://github.com/reemrafik/Robot-Invigilator

### What the study did

* **Question:** does a physical Nao robot invigilator work better than a virtual one (on a screen)? Measured with
  questionnaires (quality of invigilation, trust, animacy, intelligence, ethics) and behaviour counts.
* **System ("Invigibot"):** a laptop webcam in front of a table with **2 examinees** side by side; the Nao sits on
  the table corner and gives spoken warnings.
* **Two behaviours detected:**
  1. *Looking at the other examinee's paper:* head pose from MediaPipe face landmarks (depth difference between the
     outer eye corners, points 247 and 467). Each examinee is **calibrated** first: they swivel their head between
     two tape strips for 5 s, which sets the allowed range. Looking outside the range towards the neighbour is
     "actionable". The image is split in half, one face per half, because the library swapped the two faces.
  2. *Talking:* speech recognition on 10 s audio windows (one microphone, so not per person).
* **Warning rule for peeking (temporal):** a frame counter starts when the examinee looks towards the neighbour;
  **1 s of looking = 1 peek; a warning is given when the peek counter reaches 3.** The authors did this "to
  ensure an accurate selection of behaviours that can be categorised as cheating".
* **Studies:** an online video study (76 participants rated two 30 s clips) and an **in-person study with 26
  participants in pairs**. Each pair took two **5-minute** quizzes (10 multiple-choice programming questions), once
  with each invigilator. To provoke cheating, each participant had the other's answers on the back of their sheet,
  and the reward (up to £5) grew with the score.

### Numbers we can use

| Measure (in-person study, per participant per 5-minute quiz) | Physical robot | Virtual robot |
|---|---|---|
| Peeks (mean, SD) | 0.42 (1.39) | 0.50 (1.07) |
| Speaking (mean, SD) | 0.73 (1.82) | 1.54 (2.60) |
| Warnings (mean, SD) | 1.69 (3.37) | 1.96 (3.43) |
| Share of participants who attempted to cheat | 0.12 | 0.19 |
| Test score out of 10 | 5.69 | 5.38 |

* **Unjustified peeking warnings** (false alerts) were observed **3 times** (1 physical, 2 virtual) in 26
  sessions of 5 minutes with 2 examinees: about **1.4 per exam-hour**, or **0.7 per student-hour** (our
  calculation from the reported counts; they were found by watching, not by a labelled evaluation).
* **Detection accuracy is not measured.** The paper states the head-pose module "accurately detects the
  direction" from example images; there is no precision, recall or false-alert rate.
* **Behaviours the system missed:** one participant peeked by moving only the eyes, and moved the answer sheet
  towards the other participant. Head pose alone cannot see either.
* Speech: "almost always" detected, but delayed by the 10 s windows, and whispering was missed.
* **The authors' own limits:** only 2 examinees (future: 4-8); hard to recreate the stress of a real exam;
  cheating was rare; small sample.

### What we take from it for our experiment

| Design choice | Ahmad & Refik (2022) | PROCTA experiment now | Decision |
|---|---|---|---|
| Students watched at once | 2 | 30 (5 × 6) | We go well beyond; the room size needs other sources (see later studies). |
| Share of students who cheat | 12-19 % attempted cheating, with answers placed in front of them and a reward | 4 of 30 = 13 % | **Keep**: inside the observed range. |
| How often a student misbehaves | 0.4-0.5 peeks and 0.7-1.5 talking episodes per student per 5 min | about 0.6 cheating rounds per student per 5 min (7 rounds, 30 students, 2 min) | Same order: keep. |
| Duration of a peek | counted in 1 s units; 3 peeks → warning | head-turn rounds of 5-9 s; a turn counts after 3 s, alert at the 2nd turn | **Revise**: peeks of 1-3 s are realistic and our 3 s confirmation would miss them. Add short, repeated peeks to the scenarios and test the rule "3 looks of ≥ 1 s" (also the rule in our handoff) next to ours. |
| Per-student calibration of head direction | yes, 5 s swivel | yes, each seat's own baseline yaw | Supported: keep. |
| Head-direction method | MediaPipe face landmarks, webcam about 1 m away | pose keypoints (works at several metres) | Keep ours for robot distance; D1 shows it is accurate. |
| Exam length | 5 min | 120 s per simulated exam | Note as a limitation, or lengthen. |
| Lighting | daylight room with windows; not varied | normal + dimmed (35 %) | No evidence here; needs other sources. |
| Eyes-only peeking, moving the paper | observed, missed by their system | not simulated; paper passing simulated | Supports having material exchange (E2) as a separate event. |

### How PROCTA builds on this study

| Ahmad & Refik (2022) | PROCTA |
|---|---|
| 2 examinees at one table, fixed webcam | a mobile robot in a hall of 30 students, walking to check |
| Peeking and talking | phone use, material exchange, head direction (with look-alikes that must not alert) |
| Temporal rule: 3 peeks of 1 s | temporal confirmation + exam context (calculator, clock, invigilator hand-over) + consolidation into one alert per student |
| Detection accuracy not measured; false warnings noticed by watching | measured at the event level: precision, recall, false alerts per hour, duplicates, delay, on several datasets |
| Warns the student directly | evidence for a human invigilator; the system never decides that a student cheated |

**For the thesis:** this is the closest robot-invigilator system to PROCTA, and it already uses a temporal rule
(several peeks before a warning) for the same reason we do: to avoid wrong warnings. It does not measure how well
detection works. That is the gap PROCTA fills.

---

## S2. Mubin et al. (2020): Can a robot invigilator prevent cheating?

Mubin, O., Cappuccio, M., Alnajjar, F., Ahmad, M. I., & Shahid, S. (2020). *AI & Society* 35, 981-989.
doi:10.1007/s00146-020-00954-8

### What the study did

* **Question:** does a Nao robot deter students from cheating and keep discipline as well as a human invigilator,
  compared with no invigilator?
* **Participants:** 56 high-school students aged 15-17, in **14 groups of 4**. Robot: 6 groups (24 students),
  human: 3 groups (12), no invigilator: 5 groups (20). Video was analysed for 48 students (two recordings failed).
* **Setup:** a usability lab; **4 students in a single row**, side by side; the invigilator (human or Nao) about
  **1.5 m in front**; a smartphone hidden behind the invigilator recorded the students from the front.
* **The robot was passive:** Nao in its "autonomous mode" only turned its head towards motion or sound. It
  detected nothing and said nothing.
* **Exam:** an English reading test (8 questions), up to 20 min, then 10 min of marking each other's sheets;
  sessions lasted **18.2 min on average**.
* **Lure:** every student had the solution sheet of the neighbour's version; 2 of its 8 answers were deliberately
  wrong, so copying could be proven afterwards.
* **Labelling:** the videos were coded by hand in ELAN, once per student. Codes: time spent looking at a
  neighbour's exam materials, time talking about the exam, time talking about other things, number of times
  talking. A second coder labelled 17 % of the videos (2 sessions); agreement was moderate (0.6 < κ < 0.75).

### Numbers we can use

| Measure | Robot | Human | No invigilator |
|---|---|---|---|
| Looking at a neighbour's materials, % of session time (mean, SD) | 0.24 (0.5) | 0 (0) | 0.05 (0.17) |
| Talking about the exam, % of session time | 8.3 (7.03) | 1.41 (2.5) | 0.8 (1.43) |
| Talking about other things, % of session time | 8.9 (8.9) | 3.57 (2.33) | 5.5 (3.9) |
| Talking, utterances per 10 min | 5.2 (2.98) | 1.69 (1.48) | 3.24 (3.20) |
| Copied wrong answers (instances) | 4 (24 students) | 0 (12) | 4 (20) |

* **Looking at a neighbour is rare and short:** 0.24 % of an 18.2-minute session is about **2.6 s per student**
  in total (our calculation).
* **Copying:** 4 instances among 24 students with the robot, i.e. at most 17 % of the students.
* **Explicit cheating was rare** in every condition; once a student asked for the answers and was refused.
* **Talking was the main problem with the robot:** significantly more than with a human invigilator.
* **The authors' own limits:** small sample, novelty of the robot, an artificial lab rather than a real exam,
  low stakes (average score about 70 %).
* **Their conclusion for robot design:** "A static robot invigilator can only monitor and control a low number
  of students effectively, unless it can navigate around the classroom." A taller, more imposing and *active*
  robot that tracks gaze and responds is suggested for future work.

### What we take from it for our experiment

| Design choice | Mubin et al. (2020) | PROCTA experiment now | Decision |
|---|---|---|---|
| Group size | 4 students in a row | 30 students, 5 rows × 6 | We go beyond; the paper itself says a static robot cannot handle more without moving. |
| Share of students who copy | at most 4 of 24 (≤ 17 %) | 13 % | **Keep**: inside the range of S1 and S2. |
| Time spent looking at a neighbour | 0.24 % of session time with a robot (~2.6 s per student) | head-turn cheater looks 10-18 s in a 120 s exam; across all 30 students about 0.4 % of the time | Same order: keep. Real looks are short, which supports adding **short peeks** (see S1). |
| Invigilator distance | about 1.5 m in front of the row | robot at the front (P0), walks to ≥ 1 m beside a student | Supported: ≥ 1 m is in line with 1.5 m. |
| Camera | smartphone at about 1.5 m, frontal | robot head camera | - |
| Exam length | 18-30 min | 120 s per simulated exam | Limitation: our exams are a short window of a real exam. |
| Robot height | Nao, 58 cm, judged too small to have authority | Unitree G1, about 1.3 m | Supported: the authors recommend a taller robot. |
| Robot behaviour | passive (no detection) | active: detects, looks, walks to check | This is what the authors call for. |
| Talking | the main indiscipline with a robot | not detected (no audio) | **Gap to state:** PROCTA covers visual events only; talking is out of scope. |
| Ground-truth labelling | ELAN, second coder on 17 %, κ 0.6-0.75 | Test_1 not labelled yet | **Adopt for our own recordings:** two annotators on at least 20 % of the footage, report Cohen's κ. |

### How PROCTA builds on this study

| Mubin et al. (2020) | PROCTA |
|---|---|
| Passive robot: presence only, no detection | active detection of phone use, material exchange and head direction |
| Static robot, 4 students | mobile robot, 30 students; walks to check a student |
| Behaviour measured afterwards by human video coding | behaviour detected automatically, live, with time-stamped evidence for review |
| Suggests a robot that "tracks gaze ... and responds" | head-direction tracking with a temporal rule, so that single glances do not alert |

**For the thesis:** together, S1 and S2 show that robot-invigilator research has focused on *whether a robot
deters cheating*, not on *how reliably it detects it*. Both measured behaviour by hand afterwards, or not at all.
Both found that cheating in a lab is rare and brief, which is exactly why false alerts matter: with few real
events, a detector that alerts on every frame produces mostly false alarms.

---

## S3. Alaoui Mrani et al. (2026): Cheatomaly, weakly supervised video anomaly ranking for exam cheating detection

Alaoui Mrani, E. M., Bouayad, A., & Fardousse, K. (2026). *Front. Big Data* 9:1817120.
doi:10.3389/fdata.2026.1817120. Dataset: on request from the corresponding author.

### What the study did

* **Goal:** detect cheating in **real in-person classroom exams** from surveillance video, without defining the
  behaviours in advance: cheating is treated as an *anomaly*, a deviation from normal exam behaviour.
* **Dataset (Cheatomaly):** 94 video clips collected from public online sources and open datasets, 1920 × 1080,
  30 fps, classroom surveillance viewpoints. 48 clips with only normal behaviour (training) and 46 mixed clips
  (testing). The test clips were labelled by **two annotators independently**, who marked the time intervals of
  cheating and then agreed on the final intervals (no agreement score reported). Labels are per clip, not per
  student.
* **Method:** each clip is cut into short segments; a frozen Vision Transformer (ViT-Base) describes each frame; a
  small network scores each segment, trained with only "this clip contains cheating / does not" (Multiple Instance
  Learning, top 10 % of segment scores, margin ranking loss). Repeated over 5 splits and 15 random seeds.
* **Metrics:** ranking metrics only: PR-AUC and ROC-AUC per clip and per frame. No threshold, no alerts, no event
  counts, no false alerts over time.

### Numbers we can use

| Dataset property | Value |
|---|---|
| Clips | 94 (48 normal for training, 46 mixed for testing) |
| Resolution, frame rate | 1920 × 1080, 30 fps |
| Clip length | "30" in the paper's table (unit not given; the plotted examples are ~600 frames, i.e. ~20 s) |
| Test frames | 11,918 normal and 15,551 cheating (Table 1); the text gives 16,561 and 19,464 |

The test clips are **more than half cheating** (56 % of the frames). In a real exam cheating is rare (S2: 0.24 % of
the time spent looking at a neighbour), so the dataset is much denser than reality.

**Mix of cheating types** (share of the cheating instances):

| Type | Share |
|---|---|
| Mobile phone | 39.3 % (51.4 % in Table 1, which includes "looking around") |
| Material under the table | 24.3 % |
| Cheat sheet on paper | 13.5 % |
| Looking around | 12.1 % |
| Passing papers / interaction | 10.8 % |

**Results:**

| Method | Clip PR-AUC | Clip ROC-AUC | Frame PR-AUC | Frame ROC-AUC |
|---|---|---|---|---|
| MIL-Max (baseline) | 0.982 ± 0.011 | - | 0.709 ± 0.081 | - |
| Mean pooling + Top-K | 0.956 ± 0.033 | 0.835 ± 0.133 | 0.781 ± 0.092 | 0.754 ± 0.076 |
| MSD + Top-K | 0.950 ± 0.040 | 0.810 ± 0.117 | 0.784 ± 0.093 | 0.743 ± 0.084 |

Telling a cheating clip from a normal clip is easy (PR-AUC ~0.95); finding *when* the cheating happens is much
harder (frame PR-AUC ~0.78).

**Failure cases reported by the authors:**

| Kind | What went wrong |
|---|---|
| False positives | repeated head movements, posture adjustments, handling pens, papers or the desk |
| False negatives | brief eye movements, discreet glances, small gestures |
| Occlusion | hands and desks hide the behaviour |
| Temporal sparsity | short cheating is diluted inside long normal footage |
| Environment | lighting and camera angle change the results |
| Context | "looking sideways, adjusting posture or handling objects may be normal or suspicious depending on the situation"; the authors conclude that **context, not the model, is the central challenge**, and plan to add it (vision-language models) |

### What we take from it for our experiment

| Design choice | Cheatomaly (2026) | PROCTA experiment now | Decision |
|---|---|---|---|
| Behaviours covered | phone, under-table material, cheat sheet, looking around, passing papers | phone (hidden under the desk), head turn, paper pass | Phone + under-table = 64 % of their cases: our hidden phone covers the largest group. **Cheat sheets (13.5 %) are not modelled**: state as a gap. |
| Mix of cheating roles | phone-type ~64 %, looking ~12 %, passing ~11 % | 2 phone, 1 head turn, 1 paper pass out of 4 (50 / 25 / 25 %) | Head turns and passes are over-represented in ours; acceptable because they test the context and pair rules, but **report results per behaviour**, never only pooled (already done). |
| Look-alikes | posture changes, pens / papers / desk handling, repeated head movements | calculator, clock, glance, single look, hands in lap, hand-in | Supported; **add "stretching / posture change"** as a look-alike. |
| Lighting and camera angle | named as a cause of errors | normal / dimmed (35 %) | Supported: keep the dimmed condition. |
| How dense cheating is | 56 % of test frames | 4 of 30 students, short rounds | Ours is closer to reality (S1, S2); the density of Cheatomaly must be kept in mind when comparing. |
| Labelling | 2 independent annotators, consensus | - | Adopt (with an agreement score, as in S2). |

### How PROCTA relates to it

| Cheatomaly | PROCTA |
|---|---|
| Learns "normal" and ranks anything unusual; no behaviour definitions | defined behaviours (E1-E3) from a pre-trained detector + pose; no training |
| Output: a score per segment; no decision, no alert | output: an alert with time, student, reason and confidence |
| Metrics: PR-AUC / ROC-AUC (ranking) | event precision / recall, false alerts per hour, delay (what an invigilator experiences) |
| Context named as the main open problem | context is built in: permitted objects, clock, invigilator, repeat rule |
| Fixed surveillance cameras, labels per clip | robot camera, labels per student |

**For the thesis:** this is the most recent and closest vision paper for in-person exams. Its own conclusion,
that errors come from *context* and *short, sparse events*, is exactly what PROCTA's temporal and contextual layer
targets. It also confirms that nobody reports false alerts over time for classroom cheating detection.

### Can PROCTA be tested on Cheatomaly?

Yes, once access is granted (request draft: `docs/dataset_requests.md`):

* **E1 phone, E2 passing papers and the "looking around" part of E3** are in the dataset, in real classrooms.
* **The 48 normal clips** are ideal for measuring **false alerts per hour** when nobody cheats.
* **Labels are per clip, not per student**, so an alert counts as correct if it falls inside a labelled interval
  (any student); per-student precision cannot be measured.
* For a direct comparison with the paper, PROCTA's alerts can also be turned into frame scores to compute frame
  PR-AUC, next to our event metrics.

---

## S4. Keerthana et al. (2026): AI-based online exam proctoring system

Keerthana, R., Padmaja, S., & Kavibharathi, K. (2026). *International Journal of Creative and Open Research in
Engineering and Management* 2(4). doi:10.55041/ijcope.v2i4.1045

**Note on the source:** a new journal (volume 2); the author e-mail addresses use a generic "@email.com" domain,
and several references (e.g. the "IAOL 2023" report, Chen & Park 2024) could not be checked here. Use the paper
as an example of a typical system, and check the references before citing its numbers.

### What the study did

* **Setting:** online exams; one student in front of their own webcam (within 2 m).
* **Detectors:** MediaPipe face detection (face absent, several faces), head pose from 6 face landmarks (PnP; yaw
  smoothed with α = 0.4, alert when the yaw deviation exceeds **25°**), **YOLOv8 Nano, COCO class "cell phone",
  confidence ≥ 0.45** (the same model PROCTA starts from), browser tab switching.
* **Decision rule:** a frame is sent every **2 s**; any detection above the threshold is an alert; alerts are
  graded low / medium / high / critical; **after 5 warnings the exam session is terminated automatically**.
* **Evaluation:** 47 participants (23 honest, 24 performing scripted violations at least twice per session), six
  45-minute sessions.

### Numbers we can use

| Alert type | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| Face not detected | 142 | 8 | 11 | 94.7 % | 92.8 % | 93.7 % |
| Multiple faces | 89 | 5 | 7 | 94.7 % | 92.7 % | 93.7 % |
| Head turned away | 203 | 19 | 22 | 91.4 % | 90.2 % | 90.8 % |
| Phone detected | 76 | 4 | 9 | 95.0 % | 89.4 % | 92.1 % |
| Tab switch | 118 | 2 | 0 | 98.3 % | 100 % | 99.2 % |
| Overall | 628 | 38 | 49 | 93.7 % | 91.2 % | 92.4 % |

* **False positives per hour (our calculation):** 38 false alerts over about 35 student-hours (47 × 45 min) ≈
  **1.1 per student-hour**; head turns alone ≈ 0.5. How TP / FP were counted (per frame or per event) is not
  stated.
* **Where the false positives came from:** 61 % natural head movements while reading; 23 % the face briefly
  hidden by a hand or hair; **16 % objects that look like a phone: dark calculators, notebook edges**.
* The authors' own conclusion: these "highlight the importance of temporal smoothing, contextual analysis, and
  domain-specific fine-tuning".
* Phone misses: mostly when less than 40 % of the phone was visible.

### What we take from it

| Point | Decision |
|---|---|
| Their per-frame rule (YOLOv8n phone ≥ 0.45, yaw > 25°) is a published **basic detector** with the same model | Supports PROCTA's frame-level baseline (B0) as a fair "basic detector": it is what typical systems do. |
| False positives from reading head movements and calculators / notebook edges | Same look-alikes as ours; supports keeping calculator and desk objects, and adding **rearranging papers / notebooks**. |
| They recommend temporal smoothing and context as future work | That is PROCTA's contribution; cite as motivation. |
| Automatic session termination after 5 warnings | PROCTA deliberately does the opposite: evidence for a human; never decides alone. |
| Single webcam at < 2 m, one person | Not representative of a classroom robot; results are not directly comparable. |

---

## S5. Atoum et al.: Automated Online Exam Proctoring (OEP)

Atoum, Y., Chen, L., Liu, A. X., Hsu, S. D. H., & Liu, X. *Automated Online Exam Proctoring.* IEEE Transactions
on Multimedia (accepted manuscript, Dec 2015). Michigan State University. Dataset: http://cvlab.cse.msu.edu/project-OEP.html

### What the study did

* **Setting:** online exams at home or in an office; one test taker at a computer.
* **Sensors:** a webcam on the monitor, a second camera attached to the test taker's glasses ("wearcam", sees
  what the student sees) and a microphone. 640 × 480, 25 fps.
* **Six components, per frame:** user verification (face + clothing colour), text detection (printed text seen
  by the wearcam), speech detection, active-window count, head gaze, phone detection (a bright phone screen
  in the wearcam).
* **Temporal decision:** the per-frame outputs are summarised over a **5 s sliding window** (mean, standard
  deviation, covariance between components) and classified by an SVM. Windows of 3, 5 and 7 s were compared;
  longer windows were avoided "because the majority of cheat behaviors tend to be short".
* **Dataset:** 24 MSU students: 15 actors who cheated as they liked, and 9 students taking a real exam, whom
  the proctor tempted (talking to them, walking up, handing them a book). Sessions of ~17 min.
* **Labels:** start time, end time and type of every cheating instance; 5 types (reading text, talking to a
  person in the room, internet, calling a friend, using a phone). Labelling took **30-35 min per 17-min session**.
* **Two kinds of metric:** per 5 s segment, and **per cheating instance** (an instance counts as detected if more
  than half of its segments are flagged; a false alarm is ≥ 3 consecutive falsely flagged segments, counted **per
  cheat-free minute**).
* **Human proctors:** three people with teaching experience watched the same test videos and pressed a button
  when they saw cheating.

### Numbers we can use

| Dataset property | Value |
|---|---|
| Sessions | 24, ~17 min each (about 6.8 h in total) |
| Cheating share of the footage | ~20 % (the authors note real exams are more like 1 %) |
| Cheating instances | 569, total 7,235 s (**mean ~12.7 s per instance**, our calculation) |
| By number of instances | talking to a person 50 %, reading text 34 %, internet 10 %, phone use 4 %, phone call 3 % |
| By duration | talking 50 %, internet 21 %, reading text 16 %, phone use 12 %, phone call 1 % |

From the two pie charts (our estimate): phone-use instances are long (about 38 s each), reading text short
(about 6 s), talking about 13 s.

**Results:**

| System | Instance detection rate | False alarms per cheat-free minute |
|---|---|---|
| OEP (5 s window, multi-class SVM) | 0.80 ± 0.04 | 0.2 (≈ **12 per hour**) |
| OEP at the operating point matched to the humans | 0.85 | 0.42 |
| Human proctor 1 / 2 / 3 | 0.88 / 0.83 / 0.72 | 0.90 / 0.69 / 0.77 |
| Majority of the 3 humans | 0.85 | 0.77 |
| All 3 humans agree | 0.58 | 0.33 |

* Per segment: 87 % detection at a 2 % false-alarm rate. Phone detection found all phone instances, but there
  were only 23 of them.
* Humans needed **about 2 s** to react, marked much longer cheating than there was, and lost attention over time.
* The authors stress that what counts as cheating **depends on the exam context** (open book, oral exam) and make
  their components switchable for that reason. They propose that a human inspects the instances the system scores
  highly, rather than the system deciding.

### What we take from it for our experiment

| Design choice | OEP | PROCTA now | Decision |
|---|---|---|---|
| Temporal window | 5 s best (3-7 s tested); cheating is short | 3 s confirmation (phone 1.5 s in the robot experiment) | Supported: same order. |
| Cheating duration | mean ~12.7 s per instance; phone use ~38 s, reading ~6 s (estimates) | phone rounds 6-20 s, head turns 5-9 s, pass 2.5-5 s | Phone rounds are on the short side; keep (harder case) but note it. |
| Event-level metric | instance detected if > 50 % of its segments flagged; false alarms per cheat-free minute | event recall, false alerts per hour | Same idea; our numbers can be quoted next to theirs. |
| A reference false-alarm rate | 12 per hour for one online test taker at 80 % recall | 0-1.5 per hour for a hall of 30 (simulation) | Use as the published reference point; settings differ (online vs hall). |
| Human proctors | 0.33-0.90 false alarms per minute, ~2 s reaction | the human reviews PROCTA's alerts | Supports the design: the human is not a perfect baseline either, so the alert list must be short and precise. |
| Labelling cost | ~2 × real time per session | Test_1 not labelled | Plan ~10 min of labelling per 5 min of video, per annotator. |
| Cheating share | 20 % of the time (authors: real ≈ 1 %) | sparse (13 % of students, short rounds) | Ours is closer to reality. |
| Exam context | definition of cheating depends on the exam | context file (permitted objects, clock, invigilator) | Supported. |

### How PROCTA relates to it

OEP is the closest **method**: per-frame cues, combined over a time window, scored per instance and per cheat-free
minute. PROCTA applies the same idea to a different and harder setting: many students in one room, a mobile
robot instead of a camera on each student, look-alikes that are allowed in an exam hall (calculator, clock,
invigilator), and alerts reviewed by a human. OEP needs special hardware on every student (glasses camera,
microphone); PROCTA needs one robot per room.

---

## S6-S11. Further papers (from the literature-review sheet)

Source: the literature-review sheet "Prof_Slim_Literature_Review_AbdelrahmanAbualhuda". The details below are
taken from that sheet and have **not yet been checked against the papers themselves**.

| # | Paper | Setting | Method | Data | Reported results | Limits (per the sheet) |
|---|---|---|---|---|---|---|
| S6 | Nigam et al. (2021), systematic review of AI-based proctoring, *Educ. Inf. Technol.* 26, 6421-6445 | online | review of 43 papers (2015-2021) | none | no accuracy, precision or false-alert numbers | AI is not fully accurate → human in the loop; a calculator was misflagged as a phone |
| S7 | Malhotra & Chhabra (2026), decade-long systematic review, *Discover Education* 5, 207 | mostly online, some in-person | review of 80 papers (ML, DL, IoT, hybrid) | none | in-person examples: YOLOv8 + ECA 82.7 % at 27 FPS on two 20-min classroom videos (Zuo); TPR 0.78 at FPR 0.19 (Plocha) | **35 % of studies did not fully disclose their data, 40 % tested one model, 30 % not reproducible, 20 % no standard metrics**; 100 % results come from tiny in-house sets; a stretch mistaken for signalling; low light |
| S8 | Saba et al. (2021), L2-GraftNet + ASO, *IEEE Access* 9, 47639-47656 | in-person, classroom surveillance | CNN features from single images + feature selection + SVM / KNN | CUI-EXAM: 11,340 images (augmented ×4), 6 classes | 93.9 % accuracy, precision 75.7 % | single frames only; "looking left or right" the most confused class; one student per crop; no cross-room test |
| S9 | Anshar et al. (2026), *JOIV* 10(4), 1481-1489 | paper exam, webcam | face detection + VGG16 + SVM / KNN; YOLOv5 | ~3,000 images, 100 students, 3 classes (normal / suspicious / cheating) | ~89-93 % accuracy | head-pose thresholds set by hand; "suspicious" vs "cheating" overlap; no objects; inconsistencies |
| S10 | Motwani et al. (SSRN 3866446), AI-based proctoring for online tests | online | LBPH face recognition, YOLOv3 phone / person, head pose, voice | own webcam captures every 10 s | accuracy only | no overall quantitative evaluation |
| S11 | Haider et al. (2025), GPU-free pose estimation for invigilation, *Automation* 6, 82 | **in-person exam hall** | **YOLOv8n-pose** (as PROCTA) → nose-eye / nose-ear triangles → head angle → threshold → **duration tracking** → log | own exam room, ~60 students / day over 6 days + controlled tests; on request | 96 % accuracy for left / right / backward / normal; 6 FPS on a Raspberry Pi 5 | false positives from yawning, glancing, scratching; seating distance and camera quality disturb calibration; occlusion; one room |

### What they add

* **S11 is the closest head-direction method to ours:** the same pre-trained YOLOv8n-pose, head direction from
  the nose, eyes and ears, a duration condition before flagging, run in a real exam hall. It reports frame or
  class **accuracy**, not event recall or false alerts per hour, and names everyday movements (yawning,
  scratching, glancing) as the false-positive source. That supports both our signal choice and our temporal +
  context layer, and the event metrics.
* **S7 quantifies the evaluation gap:** a fifth of the studies report no standard metrics and a third cannot be
  reproduced. Our protocol (fixed tuning / test split, event metrics, scripts in the repository) answers that.
* **S8 and S9 classify single images:** they cannot tell a glance from a sustained look, which is exactly the
  temporal question PROCTA addresses. S8 also finds "looking left or right" the hardest class.
* **S6 and S7:** human-in-the-loop is the recommended design; calculators taken for phones and stretching taken for
  signalling are known false positives (same look-alikes as in our scenarios).
* **Datasets:** CUI-EXAM (S8) consists of single images (no time), S9 is small and in-house, S11 is on request.
  None has per-student time intervals.

---

## Dataset suitability and selection

E1 = phone interaction, E2 = material exchange, E3 = head direction. "(handoff)" marks information taken from the
literature-review handoff, not yet checked against the dataset itself.

| Dataset | Events covered | Annotations | Viewpoint | Access | Suitability for PROCTA | Use |
|---|---|---|---|---|---|---|
| **D1 Mendeley Cheating Scenario** | E3 only (head pose); also eyes, mouth | per frame, boxes + class; one pose per clip | webcam, 1 person, ~1 m | public, CC BY 4.0 | **low-medium:** tests the head-direction signal only; no on/off events, no look-alikes | **done**: head-direction check (precision 1.00, recall 0.90) |
| **Cheatomaly (S3)** | E1 (phone, under-table), E2 (passing papers), E3 (looking around), cheat sheets | time intervals per clip (2 annotators), not per student | fixed classroom surveillance cameras, 1080p | on request | **high:** real classrooms, temporal labels, 48 normal clips for false alerts per hour; no per-student labels | **selected**: main external test once access is granted |
| **OEP** (S5) | E1 (phone use, phone call: ~7 % of 569 instances), E3 proxy (talking to a person in the room: the head turns towards them); also reading notes, internet | start / end / type per cheating instance, 5 types | webcam on the monitor + camera on glasses + microphone, 1 person, 640 × 480, 25 fps | public (MSU project page; Kaggle mirror ~12 GB; check terms) | **medium:** 24 sessions × ~17 min, 80 % cheat-free → false alerts per hour and instance recall with the same definitions as ours; but online, one person, few phone instances, no classroom look-alikes | **selected**: second external test (temporal metrics), webcam stream only |
| **D2 Hussein et al. 2022** | E1 phone, E2 exchange, E3 looking; also cheat sheet and not cheating | one class per clip (file name), per student | real classroom, 2 students, camera ~3 m in front, 1080p | downloaded (Kaggle) | **medium-high:** real classroom and a robot-like viewpoint, per-student labels, normal clips; but 5-14 s clips with one behaviour each, no start / end times | **done**: frame-level vs temporal, split by participant |
| **CUI-EXAM** (S8) | looking left / right / back, passing gestures, other suspicious (6 classes) | one class per image | classroom surveillance, real exams | not stated in the sheet | **low** for the algorithm (single images, no time) | not selected |
| **Haider et al. exam room** (S11) | head direction (left / right / backward) | per frame | real exam hall, Full HD | on request | **medium:** real exam hall; head direction only | candidate (request) |
| **SCB-Dataset** (handoff) | phone, head turn (classroom) | images with boxes | classroom cameras | public | **low for the algorithm** (no time); could test the detector | not selected (no training planned) |
| **Test_1** (own) | E1, E2, E3 + calculator, pencil cases | not labelled yet | phone camera at the front, 6 students | own | **high** (robot-like view, look-alikes); needs labels | label with 2 annotators, then evaluate |
| **Webots simulation** (own) | E1, E2, E3 + 8 look-alikes | exact per student and time | robot head camera, 30 students | own | **high** for the decision rules and the robot; detector is simulated | **done**: 2 × 20 exams |
| **Staged mock exams** (to record) | E1-E3 + all look-alikes below | per student, 2 annotators | robot / front camera, 4-6 students | own | **highest**: the only source with robot viewpoint, per-student labels and every look-alike | planned (see next section) |

**Justified selection.** No public dataset combines in-person exams, per-student temporal labels and the
look-alikes that cause false alerts. Therefore: (1) **Cheatomaly** as the main external, real-classroom test of
E1/E2/E3 and of false alerts on normal footage; (2) **OEP** for long sessions and false alerts per hour in an
online setting; (3) **D1** for the head-direction module (done); (4) **own staged mock exams** for everything the
public data lacks: robot viewpoint, per-student labels, look-alikes; (5) the **Webots simulation** for the robot
strategy and controlled repetitions.

## Gaps that need staged mock-exam recordings

What no available dataset provides, and must therefore be recorded (4-6 students, 30-40 min sessions, robot or
front camera, per-student intervals labelled by two annotators with an agreement score):

**Normal actions that could trigger false alerts** (each scripted 15-40 times):

| Normal action | Could be mistaken for | Evidence |
|---|---|---|
| Using a calculator | E1 phone | S4 (16 % of false positives), Test_1 |
| Rearranging papers, turning a page, notebook on the desk | E1 phone / E2 exchange | S3, S4 (notebook edges) |
| Looking at the wall clock or the board | E3 head direction | handoff, PROCTA context rule |
| Reading head movements, stretching, posture change, neck stretch | E3 head direction | S3, S4 (61 % of false positives) |
| Handing the sheet to the invigilator | E2 exchange | S3 (interaction), PROCTA's open-desk false alert |
| Pencil case, eraser, ruler, water bottle on the desk | E1 phone | Test_1 (pencil case taken for a phone) |
| Picking up a dropped pen, hands in the lap | E1 phone under the desk | own simulation |
| A single short glance at a neighbour | E3 (should never alert) | S1, S2 (looks are short and rare) |

**Cheating behaviours missing or rare in public data:** phone hidden under the desk (seen from a robot), short
repeated peeks (1-3 s, three times, S1), passing a sheet between neighbours, a cheat sheet on the desk (S3),
the same student repeating a behaviour.

**Plus at least 2 hours of normal exam footage** with nobody cheating, to measure false alerts per hour.

## Preliminary results in the requested metrics

| Dataset | Basic detector (frame-level) | PROCTA | Source |
|---|---|---|---|
| Webots, 20 exams (front panels) | precision 0.00, recall 0.76, **24,059 false alerts / h**, 7.85 duplicates per match, delay 2.7 s | precision **1.00**, recall 0.26, **0.0 false alerts / h**, 0 duplicates, delay 19.6 s | `results/eval/webots_sim_exp.md` |
| Webots, 20 exams (open desks) | precision 0.00, recall 0.78, 24,048 false alerts / h, 7.79 duplicates, delay 1.7 s | precision **0.95**, recall 0.24, **1.5 false alerts / h**, 0 duplicates, delay 19.6 s | `results/eval/webots_sim_exp_v2.md` |
| D1 Mendeley (head direction) | per frame: precision 1.00, recall 0.90; alerts on all 24 turned clips | alerts on 19 of 24 turned clips (all ≥ 3 s), 0 of 36 others | `results/eval/mendeley/summary.md` |
| D2 Hussein (real classroom, test subjects 5-8, 18 clips) | precision 0.11, recall 0.86; 55 false + 40 duplicate alerts; 20 false alerts on clips with no PROCTA event | temporal: precision 0.44, recall 0.29; 5 false alerts, 0 duplicates, 0 on clips with no PROCTA event; live PROCTA (two flags): no alerts on single-behaviour clips | `results/eval/hussein/` |
| Test_1 (real, 4.5 min, 6 students) | 908 alerts | 26 alerts (35 × fewer); no labels yet | `results/test_1/summary.md` |

Time units: Webots false alerts per hour are per hour of exam with 30 students. The Webots recall loss comes
mainly from what one robot can see (docs/experiment.md, section 7).

---

## Running design table

Each design choice of the simulated experiment, with the published value behind it. Filled in as studies are read.

| Design choice | Current value | Evidence | Status |
|---|---|---|---|
| Share of cheating students | 13 % | 12-19 % attempted (S1); ≤ 17 % copied (S2) | supported |
| Misbehaviour frequency | ~0.6 per student per 5 min | 0.4-1.5 per student per 5 min (S1) | supported |
| Time spent looking at a neighbour | ~0.4 % of all student time | 0.24 % of session time with a robot (S2) | supported |
| Peek duration | 5-9 s | 1 s units, 3 peeks (S1); ~2.6 s in total per student per session (S2) | revise: add short peeks |
| Students per room | 30 | 2 (S1), 4 (S2); both call for more | needs source for real exam halls |
| Desk spacing | 1.25 m | - | needs source |
| Invigilator distance | ≥ 1 m from a student | ~1.5 m (S2) | supported |
| Robot size | G1, ~1.3 m | Nao (58 cm) too small to have authority (S2) | supported |
| Exam length | 120 s | 5 min (S1), 18-30 min (S2) | limitation |
| Lighting | normal / 35 % | not varied (S1, S2); lighting and camera angle cause errors in real classrooms (S3) | supported: keep dimmed condition; a lighting level still needs a source |
| Mix of cheating types | 50 % phone, 25 % head turn, 25 % paper pass | phone + under-table 64 %, cheat sheet 13.5 %, looking 12 %, passing 11 % (S3) | keep, report per behaviour; cheat sheets = gap |
| Look-alikes | calculator, clock, glance, single look, hands in lap, hand-in | posture changes, handling pens / papers, repeated head movements (S3); reading head movements, calculators, notebook edges (S4) | add stretching / posture change and rearranging papers |
| Head-direction signal | YOLOv8n-pose: nose vs eyes (yaw) | YOLOv8n-pose: nose-eye / nose-ear triangles + duration tracking (S11) | supported |
| Basic detector (baseline) | YOLOv8n per frame, alert on every positive frame | YOLOv8n phone ≥ 0.45 and yaw > 25° per frame (S4) | supported: B0 matches a published system |
| Temporal window | 3 s confirmation (phone 1.5 s) | 5 s best of 3-7 s; cheating is short (S5) | supported |
| Cheating instance duration | 2.5-20 s per round | mean ~12.7 s; phone use ~38 s, reading ~6 s (S5, estimated) | phone rounds short side; note |
| Reference false-alarm rate | 0-1.5 / h for 30 students (sim) | 12 / h for one online test taker at 80 % recall (S5); humans 20-54 / h (S5) | reference point |
| Labelling effort | - | 30-35 min per 17-min session (S5) | plan ~2 × real time |
| Camera height and distance | robot head ~1.26 m | webcam ~1 m (S1); phone camera ~1.5 m in front (S2) | needs source |
| Phone use duration | 6-20 s | - | needs source |
| Paper pass duration | 2.5-5 s | - | needs source |
| Talking | not detected | main indiscipline with a robot (S1, S2) | stated as out of scope |
| Labelling own recordings | not done yet | 2 coders, κ 0.6-0.75 on 17 % (S2); 2 independent annotators + consensus (S3) | adopt |

## Next steps

1. Add short repeated peeks (1-3 s, three times) to the scenarios and score the S1 rule (3 looks of ≥ 1 s) next to
   PROCTA's rule on the same robot frames. That gives a published baseline in our comparison.
2. Label Test_1 with two annotators on at least 20 % of the video and report Cohen's κ, as in S2.
3. Send the Cheatomaly access request; when granted, run PROCTA on the 46 test clips and the 48 normal clips.
4. Add "stretching / posture change" and "rearranging papers" look-alikes to the scenarios (S3, S4).
5. Record the staged mock exams listed above.
6. Download OEP (public) and run PROCTA on the webcam stream: instance recall and false alerts per cheat-free
   hour, directly comparable with S5's 0.80 and 12 / h.
7. Continue with the next dataset and studies; fill the design table.
