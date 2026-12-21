# PROCTA on Yanshee – where the decision rules are (explainer)

## The 30-second answer

> **"All decision rules are in one file, [`procta_yanshee/verifier.py`](procta_yanshee/verifier.py), in the class
> `Verifier`. Each rule is marked in the code with a `RULE 1` … `RULE 9` banner. The numbers they use
> (3 s, 70 %, 0.28 …) are in [`procta_yanshee/config.py`](procta_yanshee/config.py), each tagged with its rule.
> The detector (`detector.py`) only *measures*: where the phone is, where the wrists and nose are. It never
> decides anything. B0, B1, B2 and B3 all get exactly the same measurements; they differ only in which rules are
> switched on (`CONFIG_FLAGS` in config.py)."**

In VS Code, press `Ctrl+Shift+F` and search for **`RULE `** to see every rule at once.

---

## The pipeline in one picture

```
 robot camera ──► detector.py ──────────────► verifier.py ──────────────────► alerts
  (frame)         MEASURES (no decisions)       DECIDES (RULE 1-9)              (dashboard, alerts_B3.csv)
                  INPUT A: phone_near,          per frame:  RULE 1 time
                           phone_in_box                     RULE 2 who is a student
                  INPUT B: head_ratio,                      RULE 3 phone-positive?
                           head_pitch                       RULE 4 head-turned?
                                                over time:  RULE 5 B0 (frame level)  OR
                                                            RULE 6 phone 70% of 3 s
                                                            RULE 7 head 3 looks/30 s or one 5 s look
                                                            RULE 8 alert ends after 2 s
                                                            RULE 9 B3: repeat within 30 s extends
```

The live loop calls `verifier.update(t, view, observations)` once per processed frame
([launch.py:395](launch.py#L395)). `replay.py --from-obs` calls the same function on the logged observations.
That is why the live run and a replay give identical alerts.

---

## The rules at a glance

| # | Rule in plain words | Configs | Code (exact line) | Numbers (config.py) |
|---|---|---|---|---|
| A | **Measure the phone**: is a phone near a wrist / inside the person's box? | input | [detector.py:58](procta_yanshee/detector.py#L58) | 1.5 × phone diagonal |
| B | **Measure the head**: nose offset left/right and nose height | input | [detector.py:72](procta_yanshee/detector.py#L72) | – |
| 1 | **Observed time**: each view has its own clock; evidence is frozen while the robot looks away (max 30 s) | all | [verifier.py:149](procta_yanshee/verifier.py#L149) | 0.5 s max gap, 30 s max frozen |
| 2 | **Who is a student**: ignore people seen < 1 s, and people in ignore zones | B2, B3 | [verifier.py:169](procta_yanshee/verifier.py#L169) | 1 s |
| 3 | **Phone-positive frame**: B0/B1 phone near wrist *or* in box; B2/B3 near wrist *only* | all | [verifier.py:182](procta_yanshee/verifier.py#L182) | – |
| 4 | **Head-turned frame**: nose offset deviates more than 0.28 shoulder widths from "straight" | all | [verifier.py:191](procta_yanshee/verifier.py#L191) | 0.28, baseline from 15 frames |
| 5 | **B0 frame level**: every positive frame is an alert (max 1 per 5 s) | B0 | [verifier.py:242](procta_yanshee/verifier.py#L242) | 5 s cooldown |
| 6 | **Phone confirmation**: ≥ 70 % of frames positive over the last 3 s | B1–B3 | [verifier.py:262](procta_yanshee/verifier.py#L262) | 3 s, 70 % |
| 7 | **Head confirmation**: looks of ≥ 1 s; alert on 3 looks within 30 s, or one look of ≥ 5 s | B1–B3 | [verifier.py:272](procta_yanshee/verifier.py#L272) | 1 s, 3 in 30 s, 5 s |
| 8 | **Alert end**: closes after 2 s without a positive frame | B1–B3 | [verifier.py:223](procta_yanshee/verifier.py#L223) | 2 s |
| 9 | **Consolidation**: the same behaviour again within 30 s extends the old alert | B3 | [verifier.py:302](procta_yanshee/verifier.py#L302) | 30 s |

**Which config uses which rules** ([config.py:82](procta_yanshee/config.py#L82), `CONFIG_FLAGS`):

| | temporal (6, 7, 8) | context (2, 3-strict, 4-baseline) | consolidate (9) |
|---|---|---|---|
| **B0** frame level | – (uses RULE 5) | – | – |
| **B1** + temporal | ✔ | – | – |
| **B2** + context | ✔ | ✔ | – |
| **B3** PROCTA | ✔ | ✔ | ✔ |

---

## Each rule explained

### INPUT A – phone measurement · [detector.py:58](procta_yanshee/detector.py#L58)
YOLOv8n finds phone boxes, and YOLOv8n-pose finds each person with 17 keypoints (wrists, nose, shoulders …).
For every person, two facts are computed:
- `phone_in_box`: the phone's centre lies inside the person's box, enlarged by 20 %.
- `phone_near`: a wrist is closer to the phone's centre than **1.5 × the phone box diagonal**, i.e. "the phone is in the hand".

### INPUT B – head measurement · [detector.py:72](procta_yanshee/detector.py#L72)
```
head_ratio = (nose x − middle of the shoulders x) / shoulder width
```
- 0 means the nose is centred between the shoulders, so the student looks straight at the camera.
- When the head turns, the nose moves sideways: + is toward the image right, − toward the image left.
- Dividing by the shoulder width makes the value independent of how far away the student sits.
- The value is only computed if the nose and both shoulders are visible (keypoint confidence ≥ 0.3).

### RULE 1 – observed time and frozen evidence · [verifier.py:149](procta_yanshee/verifier.py#L149)
- The robot may turn its head to another part of the room. Students it cannot see are not "behaving honestly"; they are **unobserved**.
- So every view has its own clock ([verifier.py:159](procta_yanshee/verifier.py#L159)), which only runs while that view is on camera.
- A gap between frames counts as at most 0.5 s.
- Evidence for students in a view that is not being watched is **frozen**, and it continues when the robot looks back.
- New limit: after **30 s** unobserved, the evidence is too old, so it is discarded and any open alert is closed ([verifier.py:157](procta_yanshee/verifier.py#L157)).

### RULE 2 – who counts as a student · [verifier.py:169](procta_yanshee/verifier.py#L169) · B2, B3
- Someone seen for **less than 1 s** is ignored, for example a passer-by or the invigilator walking through ([verifier.py:173](procta_yanshee/verifier.py#L173)).
- An optional `exam_context.json` can mark ignore zones, such as the invigilator desk or the door ([verifier.py:176](procta_yanshee/verifier.py#L176)).

### RULE 3 – is this frame phone-positive? · [verifier.py:187](procta_yanshee/verifier.py#L187)
```python
e1 = ob.phone_near if self.context else (ob.phone_near or ob.phone_in_box)
```
- **B0/B1:** any phone near the student counts, including a phone lying on the desk.
- **B2/B3 (context):** only a phone **in the hand** counts. A visible phone that nobody holds is not phone use.

### RULE 4 – is this frame head-turned? · [verifier.py:191](procta_yanshee/verifier.py#L191)
```python
dev = ob.head_ratio - base                                      # line 210
turned = dev > self.ds.right_thr() or dev < -self.ds.left_thr()  # line 211  (both 0.28 by default)
```
- **B0/B1:** `base = 0`, so "straight" means facing the camera exactly.
- **B2/B3:** `base` is **this student's own straight-ahead position**: the median of their first 15 frames ([verifier.py:207](procta_yanshee/verifier.py#L207)).
  - A student who sits off to the side naturally faces the robot at an angle, and this baseline accounts for that.
  - `_maintain_baseline` ([verifier.py:117](procta_yanshee/verifier.py#L117)) keeps the baseline correct as posture drifts.
  - If a student seems "turned" for 20 s nearly non-stop, the first calibration was wrong (for example, they were still sitting down), so the baseline is re-learned.
- With `exam_context.json`, a turn toward an allowed side (clock, board) does not count ([verifier.py:215](procta_yanshee/verifier.py#L215)).
- **Optional "down"** (off by default, set in the demo panel): the nose drops toward the shoulders compared with the student's own level.

### RULE 5 – B0, the frame-level baseline · [verifier.py:242](procta_yanshee/verifier.py#L242) · B0 only
- Every positive frame immediately raises an alert. The only brake is **at most one alert per student and event every 5 s**.
- This copies how published per-frame systems behave. It exists so that PROCTA can be compared against it.

### RULE 6 – phone confirmation · [verifier.py:262](procta_yanshee/verifier.py#L262) · B1, B2, B3
```python
if span >= 0.8 * vs.window_s and frac >= vs.min_fraction:   # line 268
```
- Over the **last 3 s** (observed time), at least **70 %** of the frames must be phone-positive.
- The window must also be at least 80 % full (2.4 s), so a few frames right after the student appears cannot fire it.
- Result: a 1-frame flicker or a quick touch never becomes an alert.

### RULE 7 – head-turn confirmation · [verifier.py:272](procta_yanshee/verifier.py#L272) · B1, B2, B3
- A continuous turned run of **≥ 1 s** counts as **one look** ([line 282](procta_yanshee/verifier.py#L282)). Anything shorter is a glance and is ignored completely.
- The alert fires when **either** of these happens:
  - one look lasts **≥ 5 s** ([line 287](procta_yanshee/verifier.py#L287)), reason *"Head turned away for 5.1 s"*
  - **3 looks within 30 s** ([line 289](procta_yanshee/verifier.py#L289)), reason *"Head turned away 3 times within 30 s"*
- The idea comes from the "peek counter" of Ahmad and Refik: one look is not cheating, but repeated looks are.

### RULE 8 – when does an alert end? · [verifier.py:223](procta_yanshee/verifier.py#L223) · B1, B2, B3
- An open alert closes after **2 s without a single positive frame** ([line 232](procta_yanshee/verifier.py#L232)).
- One missed detection in the middle of a phone use therefore does not split the use into two alerts.

### RULE 9 – consolidation · [verifier.py:302](procta_yanshee/verifier.py#L302) · B3 only
```python
if prev is not None and t - prev.close_t <= vs.consolidate_s:   # line 308
```
- If the same student repeats the same behaviour **within 30 s** of their last alert closing, that alert is **re-opened and extended** instead of creating a new one.
- The reason text shows *"(repeat 2)"*. The invigilator gets one alert per behaviour, not one per glance.

---

## Worked example from the real session (run3, student S1)

**What happened** (ground truth, from the video): S1 holds a phone from **41.0 to 48.5 s**, then turns his head to the side from **48.5 to 60 s**.

| Config | Alerts raised | Why (rule) |
|---|---|---|
| **B0** | phone at **42.4** and **47.4**; head at **50.4** and **55.5** (4 alerts) | RULE 5: every positive frame alerts. The 2nd phone alert comes exactly 5 s after the 1st (the cooldown). |
| **B1** | phone **44.6 → 49.9**; head **55.5 → 62.3** (2 alerts) | RULE 6: the phone alert waits until 71 % of 2.9 s are positive (opens at 44.6). RULE 8: it closes 2 s after the phone disappears. RULE 7: the head alert opens when the look has lasted 5.1 s. |
| **B3** | phone **44.6 → 49.9**; *no new head alert*: the head alert opened at 24.0 s is **extended** ("repeat 2") | RULE 9: the same student had a head alert that closed less than 30 s earlier, so it is extended instead of creating a new alert. |

So, for the same 19 seconds of behaviour: B0 gives 4 alerts, B1 gives 2, and B3 gives 1 new alert plus 1 extension.
Across the whole session that is **58 → 15 → 14 → 11** alerts.

---

## Questions you may be asked

**"Where exactly is the decision made?"**
In `Verifier.update()` ([verifier.py:145](procta_yanshee/verifier.py#L145)):
- per frame: RULES 1–4
- over time: `Verifier._feed()` ([verifier.py:236](procta_yanshee/verifier.py#L236)), RULES 5–9

A new alert is created in exactly one place ([line 315](procta_yanshee/verifier.py#L315)), or in the B0 branch.

**"Does the neural network decide when to alert?"**
No. YOLO only measures: boxes, keypoints and track IDs. Every alert comes from the explicit rules above, so each alert's reason text says which rule fired and with which numbers.

**"Why do B0–B3 differ if the detector is the same?"**
They receive the *identical* observations. Only the three switches in `CONFIG_FLAGS` ([config.py:89](procta_yanshee/config.py#L89)) differ.

**"Where do the numbers 3 s, 70 %, 0.28 … come from? Did you tune them on this session?"**
- They were fixed in `config.py` before the session was recorded (thesis Table 4.2). They were not tuned on run3.
- A later sweep of 0.28 on run3 is reported only as indicative (`YANSHEE_GT_REPORT.md`, step 5).

**"What if the student turns their head for only half a second?"**
That run is shorter than 1 s, so it never counts as a look (RULE 7). Only B0 alerts on it.

**"What if the phone is just lying on the desk?"**
- B2/B3: no alert, because the phone is not near a wrist (RULE 3).
- B0/B1: it can alert.

**"What happens to evidence when the robot looks elsewhere?"**
It is frozen and continues when the robot looks back (RULE 1). After 30 s unobserved, it is discarded.

**"How do you know which student it is?"**
- The tracker (ByteTrack) gives each person an ID. Every rule runs separately per ID, i.e. per (view, track ID).
- With a seat map (`seats.json`), the alert also gets a seat label.
- Limitation: if a student is briefly lost, they may get a new ID. In run3, S1 changed from id1 to id5.

**"Can the invigilator see why an alert was raised?"**
Yes. Every alert has a readable `reason`, for example *"Phone near hand in 71% of frames over 2.9 s"* or *"Head turned away 3 times within 30 s (repeat 2)"*. It is shown on the dashboard and saved in `alerts_B3.csv`.

---

## Files you might be asked about (one line each)

| File | Job |
|---|---|
| [`launch.py`](launch.py) | Starts a session: connects to the robot, runs the loop camera → detector → verifier → dashboard, saves everything |
| [`procta_yanshee/detector.py`](procta_yanshee/detector.py) | YOLO + pose + tracking → measurements (INPUT A, B). **No decisions** |
| [`procta_yanshee/verifier.py`](procta_yanshee/verifier.py) | **All decision rules** (RULE 1–9) |
| [`procta_yanshee/config.py`](procta_yanshee/config.py) | All thresholds, tagged `[RULE n]`, and `CONFIG_FLAGS` |
| [`procta_yanshee/context.py`](procta_yanshee/context.py) | Optional exam context: ignore zones, allowed look directions (used by RULES 2 and 4) |
| [`procta_yanshee/head.py`](procta_yanshee/head.py) | Turns the robot's head (static / sweep / adaptive scan) |
| [`replay.py`](replay.py) | Re-runs the verifier on a recorded session; `--from-obs` gives exactly the live result |
| [`evaluate.py`](evaluate.py) | Compares alerts with the ground truth: recall, precision, false alerts per hour |
| [`demo_control.py`](demo_control.py) | The demo control panel in the browser (start/stop, thresholds, QR for the dashboard) |
