"""Push a demo stream of alerts to the phone dashboard (no camera, no robot needed).

  python -m procta.dashboard --session "Room B204"        # terminal 1: prints the token / QR
  python scripts/fake_alerts.py                          # terminal 2: uses the active session
  python scripts/fake_alerts.py --token <t> --delay 2

7 alerts over ~30 s, drawn frames of a simple exam hall (no real people). Alert 4 is extended twice by
consolidation (PATCH), as the verification layer does when the same student repeats the behaviour.
Every packet says config "demo", so demo taps never mix with B0 / B3 data in decision_summary.py.
"""

import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from procta.dashboard import client  # noqa: E402
from procta.dashboard.frames import FrameBuffer  # noqa: E402
from procta.temporal import Alert  # noqa: E402

ROWS, COLS = 5, 6
W, H = 1280, 720


def seat_xy(r, c):
    """Centre of a student in the drawn view (camera at the front, row 1 nearest and largest)."""
    scale = 1.0 - (r - 1) * 0.13
    y = int(560 - (r - 1) * 95)
    x = int(W / 2 + (c - 3.5) * 175 * scale)
    return x, y, scale


def draw(t, target=None, kind=None, k=0.0):
    """One frame of the hall at time t; the target student does `kind` with progress k (0..1)."""
    img = np.full((H, W, 3), (236, 232, 226), np.uint8)
    cv2.rectangle(img, (0, 0), (W, 120), (210, 214, 220), -1)                       # back wall
    cv2.rectangle(img, (W // 2 - 220, 20), (W // 2 + 220, 95), (70, 90, 70), -1)   # board
    for r in range(ROWS, 0, -1):
        for c in range(1, COLS + 1):
            x, y, s = seat_xy(r, c)
            sway = int(3 * np.sin(t * 1.3 + r * 2 + c))                             # everyone moves a little
            head = (x + sway, int(y - 70 * s))
            hx, hy = head
            body = (52, 70, 110) if (r + c) % 3 else (90, 60, 60)
            if (r, c) == target and kind == "head":
                hx += int(28 * s * k)
            cv2.ellipse(img, (x, int(y - 20 * s)), (int(34 * s), int(44 * s)), 0, 0, 360, body, -1)
            cv2.circle(img, (hx, hy), int(20 * s), (150, 180, 215), -1)
            cv2.rectangle(img, (int(x - 60 * s), int(y + 10 * s)), (int(x + 60 * s), int(y + 34 * s)), (250, 250, 250), -1)
            cv2.rectangle(img, (int(x - 60 * s), int(y + 10 * s)), (int(x + 60 * s), int(y + 34 * s)), (60, 60, 60), 1)
            if (r, c) == target and kind == "phone":
                py = int(y + (10 + 30 * k) * s)
                cv2.rectangle(img, (int(x + 8 * s), py), (int(x + 24 * s), py + int(28 * s)), (30, 30, 30), -1)
            if (r, c) == target and kind == "exchange":
                px = int(x + 60 * s + 110 * s * k)
                cv2.rectangle(img, (px - int(18 * s), int(y)), (px + int(18 * s), int(y + 24 * s)), (255, 255, 255), -1)
                cv2.rectangle(img, (px - int(18 * s), int(y)), (px + int(18 * s), int(y + 24 * s)), (120, 120, 120), 1)
    cv2.putText(img, f"demo {t:5.1f}s", (16, H - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (90, 90, 90), 1, cv2.LINE_AA)
    return img


def box_of(r, c, wide=False):
    x, y, s = seat_xy(r, c)
    return (int(x - 70 * s), int(y - 100 * s), int(x + (190 if wide else 70) * s), int(y + 50 * s))


DEMO = [  # (row, col, event type, drawn behaviour, confidence, positive ratio)
    (3, 2, "phone_in_hand", "phone", 0.81, 0.92),
    (1, 4, "head_turned", "head", 0.74, 0.88),
    (2, 3, "material_exchange", "exchange", 0.66, 0.81),
    (4, 5, "phone_in_hand", "phone", 0.58, 0.72),          # extended twice below
    (5, 2, "head_turned", "head", 0.69, 0.85),
    (2, 6, "phone_in_hand", "phone", 0.47, 0.64),
    (1, 1, "material_exchange", "exchange", 0.72, 0.9),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--token", default=None, help="session token (default: the running session, sessions/active.json)")
    ap.add_argument("--delay", type=float, default=4.0, help="seconds between alerts")
    ap.add_argument("--count", type=int, default=len(DEMO))
    args = ap.parse_args()
    token = args.token or client.active_token()
    if not token:
        sys.exit("No session: start  python -m procta.dashboard --session \"Room B204\"  first, or pass --token.")
    print(f"pushing {args.count} demo alerts to session {token} at {client.base_url()}")
    t = 0.0
    for i, (r, c, ev, kind, conf, ratio) in enumerate(DEMO[:args.count], 1):
        fb = FrameBuffer(seconds=8, height=480)
        for j in range(25):                                  # 3 s of the behaviour building up
            fb.push(t + j / 8, draw(t + j / 8, (r, c), kind, j / 24))
        seat = f"R{r}S{c}" + (f"+R{r}S{c + 1}" if kind == "exchange" else "")
        a = Alert(seat, ev, t + 3.0, t, conf, ratio)
        packet = client.packet_from_alert(a, "demo", point="front", grid=(ROWS, COLS))
        frames = fb.snapshot(a.t_start, a.t_alert, box_of(r, c, kind == "exchange"),
                             f"{seat} {packet['event_name'].lower()}")
        client.push_alert(token, packet, frames, key=i)
        client.flush()
        print(f"  {i}. {seat:10s} {packet['event_name']}")
        if i == 4:                                           # the same student repeats it: alert extended
            for n in (2, 3):
                time.sleep(args.delay / 2)
                client.update_alert(token, 4, {"sightings": n, "last_seen": round(t + 3 + 6 * n, 1)})
                client.flush()
                print(f"     alert 4 extended: seen {n} times")
        t += 9.0
        time.sleep(args.delay)
    print("done - decide OK / Ignore on the phone; decisions go to sessions/<token>/decisions.csv")


if __name__ == "__main__":
    main()
