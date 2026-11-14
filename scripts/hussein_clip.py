"""Explainer clip: PROCTA vs the frame-level detector on one clip of the Hussein et al. (2022) dataset.

  python scripts/hussein_clip.py --clip v_c3_s1 [--yaw 0.18] [--slow 2]

Top: the video with pose, phone boxes, each student's head yaw and the signals that are "on".
Bottom: per student a timeline - labelled cheating, raw signal, frame-level alerts (orange ticks: one per frame)
and PROCTA's alerts (blue: one per confirmed event), with a cursor.
Output: results/eval/hussein/clips/<clip>_explained.mp4 (shows real people: never committed to git).
"""

import argparse
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import eval_hussein as H  # noqa: E402
from procta.config import load_config  # noqa: E402
from procta.detect import load_detections  # noqa: E402
from procta.draw import draw_pose  # noqa: E402
from procta.signals import SignalExtractor  # noqa: E402
from procta.temporal import run_policy, signal_mode  # noqa: E402

DATA = Path(r"C:/Users/Ar/Downloads/archive (2)/Dataset_cheating")
W, VH, PH = 1280, 720, 360
FONT = cv2.FONT_HERSHEY_SIMPLEX
ORANGE, BLUE, GREEN, GREY, WHITE, RED = (0, 140, 255), (230, 160, 60), (90, 200, 90), (130, 130, 130), (235, 235, 235), (70, 70, 235)
EVN = {"phone_in_hand": "phone", "head_turned": "head turn", "material_exchange": "exchange"}


def signals_per_frame(frames, cfg, tracks):
    sig = SignalExtractor(cfg, signal_mode("improved"))
    out = []
    for fr in frames:
        s = sig(fr)
        on = {}
        for (tid, ev), c in s.items():
            if ev not in EVN:
                continue
            ids = [tracks.get(int(t)) for t in str(tid).split("+") if str(t).strip().isdigit()]
            if ids and None not in ids:
                for i in ids:
                    on.setdefault(i, set()).add(ev)
        out.append((fr["t"], on, dict(sig.head_yaw)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip", default="v_c3_s1")
    ap.add_argument("--yaw", type=float, default=0.25)
    ap.add_argument("--slow", type=float, default=2.0, help="slow motion factor (clips are 5-14 s)")
    a = ap.parse_args()
    meta, frames = load_detections(H.DET / f"{a.clip}.jsonl")
    c, subjects, pair = H.parse(a.clip)
    cfg = load_config(None)
    cfg.calibration_frames, cfg.head_yaw_thr = 8, a.yaw
    tracks = H.side_map(frames, pair)
    sid_of = {v: k for k, v in tracks.items()}
    al = {m: H.alerts_for(frames, m, cfg, tracks) for m in ("frame", "improved_exp")}
    sigs = signals_per_frame(frames, cfg, tracks)
    times = [f["t"] for f in frames]
    dur = meta.get("duration_s") or times[-1]
    labels = H.labels_for(c, subjects, dur)
    who = [f"s{pair[0]}", f"s{pair[1]}"]

    out_dir = H.OUT / "clips"
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = out_dir / f"{a.clip}_raw.avi"
    cap = cv2.VideoCapture(str(DATA / f"{a.clip}.MOV"))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24
    vw = cv2.VideoWriter(str(raw), cv2.VideoWriter_fourcc(*"MJPG"), fps / a.slow, (W, VH + PH))
    sx, sy = W / meta.get("wh", [1920, 1080])[0] if "wh" in meta else W / 1920, VH / 1080
    n = 0
    x0, x1 = 170, W - 20

    def tx(t):
        return int(x0 + (x1 - x0) * t / dur)

    while True:
        ok, img = cap.read()
        if not ok:
            break
        t = n / fps
        n += 1
        k = int(np.argmin([abs(tt - t) for tt in times]))
        fr = frames[k]
        img = cv2.resize(img, (W, VH))
        _, on, yaw = sigs[k]
        for p in fr["persons"]:
            sid = tracks.get(p["id"])
            if sid is None:
                continue
            b = [int(p["box"][0] * sx), int(p["box"][1] * sy), int(p["box"][2] * sx), int(p["box"][3] * sy)]
            active = on.get(sid, set())
            col = RED if active else GREEN
            cv2.rectangle(img, (b[0], b[1]), (b[2], b[3]), col, 2)
            draw_pose(img, [[x * sx, y * sy, cc] for x, y, cc in p["kps"]])
            y_ = yaw.get(p["id"])
            txt = f"{sid}  yaw {y_:+.2f}" if y_ is not None else sid
            ty = b[1] if b[1] > 110 else b[1] + 32         # keep the tag clear of the title lines
            cv2.rectangle(img, (b[0], ty - 30), (b[0] + 260, ty), (0, 0, 0), -1)
            cv2.putText(img, txt, (b[0] + 6, ty - 8), FONT, 0.7, WHITE, 2)
            if active:
                cv2.putText(img, " + ".join(EVN[e] for e in sorted(active)), (b[0] + 6, b[3] - 10), FONT, 0.8, RED, 2)
        for ph in fr.get("phones", []):
            bb = ph.get("box", ph) if isinstance(ph, dict) else ph
            cv2.rectangle(img, (int(bb[0] * sx), int(bb[1] * sy)), (int(bb[2] * sx), int(bb[3] * sy)), ORANGE, 2)
        cv2.putText(img, f"{a.clip}: {H.CLASSES[c][1]}  (labelled: {', '.join(l['student_id'] for l in labels) or 'nobody'})",
                    (12, 34), FONT, 0.85, WHITE, 2)
        cv2.putText(img, f"t = {t:4.1f} s   (x{1 / a.slow:.1f} speed)", (12, 68), FONT, 0.7, WHITE, 2)
        panel = np.full((PH, W, 3), 28, np.uint8)
        y = 20
        for s in who:
            cv2.putText(panel, s + (" (left)" if s == who[0] else " (right)"), (12, y + 22), FONT, 0.65, WHITE, 2)
            rows = [("label", GREEN), ("signal", RED), ("frame-level", ORANGE), ("temporal", BLUE)]
            for j, (name, col) in enumerate(rows):
                yy = y + 34 + j * 26
                cv2.putText(panel, name, (60, yy + 14), FONT, 0.45, GREY, 1)
                cv2.rectangle(panel, (x0, yy), (x1, yy + 18), (45, 45, 45), -1)
                if name == "label":
                    for l in labels:
                        if s in l["student_id"].split("+"):
                            cv2.rectangle(panel, (tx(0), yy), (tx(dur), yy + 18), col, -1)
                elif name == "signal":
                    for tt, o, _ in sigs:
                        if s in o:
                            cv2.rectangle(panel, (tx(tt), yy), (tx(tt) + 3, yy + 18), col, -1)
                else:
                    m = "frame" if name == "frame-level" else "improved_exp"
                    for x in al[m]:
                        if s in x["track_id"].split("+") and x["event_type"] in EVN:
                            cv2.rectangle(panel, (tx(x["t_alert"]), yy), (tx(x["t_alert"]) + 2, yy + 18), col, -1)
                            if m == "improved_exp":
                                cv2.putText(panel, f"ALERT {EVN[x['event_type']]} {x['t_alert']:.1f}s",
                                            (tx(x["t_alert"]) + 6, yy + 14), FONT, 0.45, WHITE, 1)
            y += 34 + 4 * 26 + 18
        nf = sum(1 for x in al["frame"] if x["event_type"] in EVN and x["t_alert"] <= t)
        npc = sum(1 for x in al["improved_exp"] if x["event_type"] in EVN and x["t_alert"] <= t)
        cv2.putText(panel, f"alerts so far:  frame-level {nf}   temporal confirmation {npc}", (12, PH - 14), FONT, 0.7, WHITE, 2)
        cv2.line(panel, (tx(t), 40), (tx(t), PH - 40), WHITE, 1)
        vw.write(np.vstack([img, panel]))
    vw.release()
    mp4 = out_dir / f"{a.clip}_explained.mp4"
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        ff = "ffmpeg"
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(raw), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-crf", "23", str(mp4)], check=True)
    raw.unlink()
    print(f"-> {mp4}   frame-level {len(al['frame'])} alerts, temporal {len(al["improved_exp"])}")


if __name__ == "__main__":
    main()
