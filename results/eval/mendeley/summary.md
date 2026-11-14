# Mendeley online-exam dataset: PROCTA head-direction check

15048 labelled frames, 60 scenarios, 3 subjects. 'Turned' = head classes 0 and 4 (sideways); facing the screen, head up and head down are negatives. Threshold |yaw| >= 0.25.

## Per frame (the head-turn signal alone)

| precision | recall | accuracy | TP | FP | FN | TN |
|---|---|---|---|---|---|---|
| 1.00 | 0.90 | 0.96 | 5739 | 0 | 618 | 8691 |

| labelled head pose | frames | signal says 'turned' | no face found |
|---|---|---|---|
| 0 turned (side A) | 2948 | 90% | 0% |
| 1 down | 2531 | 0% | 0% |
| 2 up | 2498 | 0% | 0% |
| 3 facing screen | 3662 | 0% | 0% |
| 4 turned (side B) | 3409 | 91% | 0% |

## Per scenario: frame-level vs the temporal rule (3 s at >= 60 %, assuming 30 fps)

| scenarios | count | frame-level: scenarios with >= 1 alert | frame-level alerts (frames) | temporal rule fires |
|---|---|---|---|---|
| head turned sideways | 24 | 24 | 5739 | 19 |
| not turned (screen, up, down) | 36 | 0 | 0 | 0 |

Scenarios shorter than the 3 s window can never fire under the temporal rule.
