"""In-simulation display: camera view with detections, temporal progress bars, alerts and the
robot state, plus a top-down hall map. Drawn with OpenCV into images that the controllers paste
into Webots Display devices (and save as evidence / clips), so the display, the evidence and the
clips show exactly the same thing.
"""

import math

import cv2
import numpy as np

import hall_layout as H

EV_SHORT = {"phone_in_hand": "phone", "phone_on_desk": "phone desk", "head_turned": "head turn",
            "material_exchange": "exchange", "looking_down": "look down", "body_movement": "movement",
            "unusual_seat_movement": "seat move"}
STATE_COL = {"PATROL": (200, 200, 200), "OBSERVE": (255, 200, 80), "RE-OBSERVE": (0, 200, 255),
             "CONFIRMED": (60, 60, 255), "REJECTED": (180, 180, 180), "BLOCKED": (0, 140, 255),
             "WAIT": (0, 200, 255), "STATIC": (255, 200, 80), "OVERVIEW": (255, 200, 80)}
RED, GREEN, YELLOW, WHITE = (40, 40, 230), (60, 200, 60), (0, 210, 255), (255, 255, 255)


def _text(img, s, org, scale=0.45, col=WHITE, thick=1, bg=None):
    if bg is not None:
        (w, h), _ = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
        x, y = org
        cv2.rectangle(img, (x - 2, y - h - 3), (x + w + 2, y + 3), bg, -1)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, col, thick, cv2.LINE_AA)


def draw_hud(frame, dets, episodes, records, state, detail, cond, t, robot_pose=None, alerted=(), log_lines=()):
    """frame: BGR camera image. dets: Perception.dets. episodes: Pipeline.episodes().
    records: [(t, seat, event, conf)] logged alerts. Returns a new BGR image."""
    img = frame.copy()
    h, w = img.shape[:2]
    for d in dets:
        u, v = map(int, d["uv"])
        bw, bh = (max(int(x), 8) for x in d["size_px"])
        x1, y1 = u - bw // 2, v - bh // 2
        if d["label"] == "student":
            hot = any(d["seat"] in str(s) for s in alerted)
            col = RED if hot else GREEN
            cv2.rectangle(img, (x1, y1), (x1 + bw, y1 + min(bh, int(bw * 1.1))), col, 2 if hot else 1)
            _text(img, d["seat"], (x1 + 2, y1 + 13), 0.42, col, 1, (0, 0, 0))
        else:
            col = RED if d["label"].startswith("phone") or "exchange" in d["label"] else YELLOW
            cv2.rectangle(img, (x1, y1), (x1 + bw, y1 + bh), col, 2)
            _text(img, f"{d['label']} {d['conf']:.2f}", (x1, y1 - 4), 0.42, col, 1, (0, 0, 0))

    # top banner: condition, time, robot state
    cv2.rectangle(img, (0, 0), (w, 30), (20, 20, 20), -1)
    _text(img, f"PROCTA sim  cond {cond}  t={t:6.1f}s", (8, 20), 0.55, WHITE, 1)
    col = STATE_COL.get(state, WHITE)
    _text(img, f"{state} {detail}".strip(), (290, 20), 0.6, col, 2)
    if robot_pose is not None:
        _text(img, f"robot ({robot_pose[0]:+.1f}, {robot_pose[1]:+.1f})", (w - 190, 20), 0.45, (180, 180, 180), 1)

    # left panel: the robot's last decisions (why it looks / walks / confirms / rejects)
    if log_lines:
        lines = list(log_lines)[-5:]
        x0, y0 = 6, 38
        w_panel = max(cv2.getTextSize(s_, cv2.FONT_HERSHEY_SIMPLEX, 0.4, 1)[0][0] for s_ in lines) + 14
        cv2.rectangle(img, (x0 - 4, y0 - 4), (x0 + max(w_panel, 160), y0 + 16 + 17 * len(lines)), (20, 20, 20), -1)
        _text(img, "decisions", (x0, y0 + 9), 0.4, (200, 200, 200))
        for i, s_ in enumerate(lines):
            col = RED if "CONFIRMED" in s_ else (170, 170, 170) if "REJECTED" in s_ else (0, 210, 255)
            _text(img, s_, (x0, y0 + 26 + 17 * i), 0.4, col)

    # right panel: temporal progress of open episodes
    eps = sorted(episodes, key=lambda e: -e[1] / max(e[2], 1e-6))[:7]
    if eps:
        x0, y0 = w - 250, 40
        cv2.rectangle(img, (x0 - 6, y0 - 4), (w - 4, y0 + 22 * len(eps) + 18), (20, 20, 20), -1)
        _text(img, "temporal confirmation (3 s rule)", (x0, y0 + 10), 0.4, (200, 200, 200))
        for i, (key, on_t, need, conf, alerted_ep) in enumerate(eps):
            y = y0 + 22 + 22 * i
            frac = min(1.0, on_t / max(need, 1e-6))
            cv2.rectangle(img, (x0, y), (x0 + 120, y + 12), (70, 70, 70), -1)
            cv2.rectangle(img, (x0, y), (x0 + int(120 * frac), y + 12), RED if alerted_ep else YELLOW, -1)
            _text(img, f"{key[0]} {EV_SHORT.get(key[1], key[1])} {conf:.2f}", (x0 + 126, y + 11), 0.38,
                  RED if alerted_ep else WHITE)

    # bottom: last alerts
    recent = records[-4:]
    if recent:
        y0 = h - 22 * len(recent) - 8
        cv2.rectangle(img, (0, y0 - 6), (430, h), (20, 20, 20), -1)
        for i, (ta, seat, ev, conf) in enumerate(recent):
            fresh = t - ta < 4
            _text(img, f"ALERT {ta:6.1f}s  {seat}  {EV_SHORT.get(ev, ev)}  conf {conf:.2f}", (8, y0 + 12 + 22 * i),
                  0.5, RED if fresh else (170, 170, 230), 2 if fresh else 1)
    return img


def draw_map(robot_pose, path_xy=(), alerted=(), candidates=(), blocked_xy=(), points=None, size=(320, 240),
             target=None, cam_fov=1.204, torso=0.0):
    """Top-down map: x (front) is up, y (students' left) is left."""
    W, Hh = size
    img = np.full((Hh, W, 3), 245, np.uint8)
    sx = (Hh - 16) / H.HALL_X
    sy = (W - 16) / H.HALL_Y
    s = min(sx, sy)
    ox, oy = W / 2, Hh / 2

    def px(x, y):
        return int(ox - y * s), int(oy - x * s)

    cv2.rectangle(img, px(H.X_MAX, H.Y_MAX), px(H.X_MIN, H.Y_MIN), (90, 90, 90), 1)
    for seat in H.seat_ids():
        dx, dy = H.desk_xy(seat)
        a, b = px(dx + H.DESK_D / 2, dy + H.DESK_W / 2), px(dx - H.DESK_D / 2, dy - H.DESK_W / 2)
        col = (170, 200, 220)
        if any(seat in str(k) for k in alerted):
            col = RED
        elif any(seat in str(k) for k in candidates):
            col = YELLOW
        cv2.rectangle(img, a, b, col, -1)
        cx, cy = H.student_xy(seat)
        cv2.circle(img, px(cx, cy), 2, (80, 80, 80), -1)
    for (bx, by) in blocked_xy:
        p = px(bx, by)
        cv2.rectangle(img, (p[0] - 4, p[1] - 4), (p[0] + 4, p[1] + 4), (0, 120, 255), -1)
        cv2.line(img, (p[0] - 6, p[1] - 6), (p[0] + 6, p[1] + 6), (0, 0, 200), 2)
    for pid, (x, y, _) in (points or H.PERMITTED_POINTS).items():
        cv2.circle(img, px(x, y), 4, (150, 110, 60), 1)
        _text(img, pid, (px(x, y)[0] + 4, px(x, y)[1] - 3), 0.3, (150, 110, 60))
    pts = [px(x, y) for x, y in path_xy]
    for a, b in zip(pts, pts[1:]):
        cv2.line(img, a, b, (255, 150, 0), 1, cv2.LINE_AA)
    if target is not None:
        cv2.circle(img, px(*target), 6, (0, 200, 255), 2)
    if robot_pose is not None:
        x, y, yaw = robot_pose
        p = px(x, y)
        look = yaw + torso
        for da in (-cam_fov / 2, cam_fov / 2):
            e = px(x + 3 * math.cos(look + da), y + 3 * math.sin(look + da))
            cv2.line(img, p, e, (255, 200, 120), 1, cv2.LINE_AA)
        cv2.circle(img, p, 5, (200, 60, 0), -1)
        e = px(x + 0.6 * math.cos(yaw), y + 0.6 * math.sin(yaw))
        cv2.line(img, p, e, (200, 60, 0), 2)
    _text(img, "front", (W // 2 - 14, 10), 0.32, (90, 90, 90))
    return img


def to_display(display, bgr):
    """Paste a BGR image into a Webots Display (scaled to the display size)."""
    from controller import Display
    dw, dh = display.getWidth(), display.getHeight()
    if bgr.shape[1] != dw or bgr.shape[0] != dh:
        bgr = cv2.resize(bgr, (dw, dh), interpolation=cv2.INTER_AREA)
    bgra = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
    ref = display.imageNew(bgra.tobytes(), Display.BGRA, dw, dh)
    display.imagePaste(ref, 0, 0, False)
    display.imageDelete(ref)
