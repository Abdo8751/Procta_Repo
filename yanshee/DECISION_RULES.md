# Where PROCTA decides – the simple version

## 1. One sentence

> **The detector only *measures* (where is the phone, where are the wrists and the nose).
> All *decisions* are 9 small functions in [`procta_yanshee/verifier.py`](procta_yanshee/verifier.py), called
> `rule1_…` to `rule9_…`. Their numbers are in [`config.py`](procta_yanshee/config.py).**

## 2. The recipe (this is the whole decision process)

Open [verifier.py line 115](procta_yanshee/verifier.py#L115). This function runs once for every camera frame:

```python
def update(self, t, view, observations):
    clock = rule1_observed_time(...)                    # RULE 1  which clock / how much time passed

    for each person in the frame:
        if not rule2_is_student(...):  skip them        # RULE 2  passer-by? -> ignore

        phone     = rule3_phone_in_this_frame(...)      # RULE 3  yes / no
        decide_over_time(phone)                         # RULE 6  (B0: RULE 5)  -> maybe an alert

        head_away = rule4_head_away_in_this_frame(...)  # RULE 4  yes / no
        decide_over_time(head_away)                     # RULE 7  (B0: RULE 5)  -> maybe an alert

    rule8_end_alerts(...)                               # RULE 8  close alerts with no evidence for 2 s
```

`decide_over_time` uses RULE 9 when it is about to raise an alert: if the same student had the same alert less than 30 s ago, the old alert is extended instead of a new one being made.

**Two steps, in short:**
- **Step 1, per frame (RULES 1–4):** *"Is the phone in use / is the head turned away **in this picture**?"* The answer is yes or no.
- **Step 2, over time (RULES 5–9):** *"Has it been yes **long enough or often enough** to be worth an alert?"*

## 3. The 9 rules, with the exact place in the code

Click a function name to jump to the code. Each one starts with a plain-English explanation.

| Rule | Function | The question it answers | Answer in numbers |
|---|---|---|---|
| **1** | [`rule1_observed_time`](procta_yanshee/verifier.py#L155) | How much time passed *for the students in this view*? | gaps count max 0.5 s; evidence older than 30 s is discarded |
| **2** | [`rule2_is_student`](procta_yanshee/verifier.py#L172) | Is this person a student, or someone walking by? | seen < 1 s → ignore *(B2, B3)* |
| **3** | [`rule3_phone_in_this_frame`](procta_yanshee/verifier.py#L187) | Is the phone in use in this picture? | phone within 1.5 × its size of a wrist |
| **4** | [`rule4_head_away_in_this_frame`](procta_yanshee/verifier.py#L196) | Is the head turned away in this picture? | nose moved > 0.28 shoulder widths ([line 219](procta_yanshee/verifier.py#L219)) |
| **5** | [`rule5_frame_level`](procta_yanshee/verifier.py#L233) | *B0 only:* alert on every "yes"? | yes, max 1 alert per 5 s |
| **6** | [`rule6_phone_confirmed`](procta_yanshee/verifier.py#L245) | Phone in use long enough? | ≥ 70 % of the frames of the last 3 s |
| **7** | [`rule7_head_confirmed`](procta_yanshee/verifier.py#L255) | Head turned away long or often enough? | one look ≥ 5 s, **or** 3 looks (each ≥ 1 s) within 30 s |
| **8** | [`rule8_end_alerts`](procta_yanshee/verifier.py#L281) | When is the alert over? | 2 s with no "yes" |
| **9** | [`rule9_recent_alert_to_extend`](procta_yanshee/verifier.py#L296) | *B3 only:* same thing again soon? | within 30 s → extend the old alert |

Below the rules, from [line 309](procta_yanshee/verifier.py#L309), the file says **"BOOKKEEPING – no decisions below this line"**.

## 4. B0, B1, B2, B3 = the same rules, switched on or off

All four get **exactly the same measurements**. The only difference is three switches, `CONFIG_FLAGS` in
[config.py](procta_yanshee/config.py#L89):

| | Step 2 uses | RULE 2 + strict RULE 3 + own "straight" in RULE 4 | RULE 9 |
|---|---|---|---|
| **B0** frame level | RULE 5 (every yes = alert) | off | off |
| **B1** + temporal | RULES 6, 7, 8 | off | off |
| **B2** + context | RULES 6, 7, 8 | **on** | off |
| **B3** = PROCTA | RULES 6, 7, 8 | **on** | **on** |

## 5. A real example (run3, student S1)

S1 used his phone from 41.0 to 48.5 s.

| | What happened | Rule |
|---|---|---|
| **B0** | alert at 42.4 s, **another** at 47.4 s | RULE 5: every yes alerts; the 2nd comes 5 s later (cooldown) |
| **B3** | **one** alert, open 44.6 → 49.9 s | RULE 6: waits until 71 % of 2.9 s are yes (44.6 s). RULE 8: ends 2 s after the phone is gone (49.9 s) |

Then he turned his head away from 48.5 to 60 s:

| | What happened | Rule |
|---|---|---|
| **B0** | alerts at 50.4 s **and** 55.5 s | RULE 5 |
| **B1** | one alert at 55.5 s, *"Head turned away for 5.1 s"* | RULE 7: the look lasted 5 s |
| **B3** | **no new alert**: his head alert from 24 s was extended (*"repeat 2"*) | RULE 9: same student, same behaviour, within 30 s |

Whole session: **B0 58 alerts → B1 15 → B2 14 → B3 11.**

## 6. Questions you may be asked – short answers

| Question | Answer |
|---|---|
| Where is the decision made? | `Verifier.update()` in verifier.py; every decision is one of the `rule1`–`rule9` functions. |
| Does the neural network decide? | No. YOLO only measures (boxes, keypoints, IDs). The rules decide, and every alert says which rule fired (*"Phone near hand in 71% of frames over 2.9 s"*). |
| Why are B0–B3 different with the same detector? | Same measurements; the three switches in `CONFIG_FLAGS` turn rules on or off. |
| A glance of half a second? | Less than 1 s, so it is not a look (RULE 7). Only B0 alerts. |
| Phone lying on the desk? | B2/B3: no alert, because it is not near a wrist (RULE 3). B0/B1 may alert. |
| Robot looks elsewhere? | The evidence is paused, not lost (RULE 1). After 30 s unseen, it is discarded. |
| Where do 3 s, 70 %, 0.28 come from? | Fixed in config.py before the session (thesis Table 4.2), not tuned on run3. |
| How is the head measured? | (nose x − shoulder middle x) / shoulder width; 0 = facing the camera ([detector.py line 72](procta_yanshee/detector.py#L72)). |
| How do you know which student? | The tracker gives each person an ID, and all rules run per ID. Limit: a student briefly lost can get a new ID. |

## 7. The other files (one line each)

| File | Job |
|---|---|
| [`launch.py`](launch.py) | Runs a session: robot camera → detector → verifier → dashboard; saves everything |
| [`detector.py`](procta_yanshee/detector.py) | YOLO + pose + tracking → **measurements only** (INPUT A phone, INPUT B head) |
| [`verifier.py`](procta_yanshee/verifier.py) | **All decisions** (RULES 1–9) |
| [`config.py`](procta_yanshee/config.py) | All numbers, each tagged `[RULE n]`, and the B0–B3 switches |
| [`context.py`](procta_yanshee/context.py) | Optional exam context: ignore zones, allowed look directions |
| [`head.py`](procta_yanshee/head.py) | Turns the robot's head (static / sweep / adaptive) |
| [`replay.py`](replay.py) | Re-runs the rules on a recorded session (same result as live) |
| [`evaluate.py`](evaluate.py) | Compares alerts with the ground truth (recall, precision, false alerts/h) |
| [`demo_control.py`](demo_control.py) | The demo control panel in the browser |
