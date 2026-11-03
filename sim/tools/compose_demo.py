"""Demo video: the Webots 3D view (follow camera) with the robot's in-sim display underneath.

  python sim/tools/compose_demo.py [--dir results/sim_demo]

Webots' movie recorder captures the 3D view without the Display overlays, so the display images
the robot saved while running (snapshots/<sim time>s.jpg, snapshots_s ~0.25) are stacked under the
movie frame with the same sim time (movie acceleration 1: 1 s of video = 1 s of sim time).
-> <dir>/procta_demo_final.mp4 (H.264)
"""

import argparse
import bisect
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/sim_demo")
    d = ROOT / ap.parse_args().dir
    snaps = sorted((float(p.stem[:-1]), p) for p in (d / "snapshots").glob("*s.jpg"))
    times = [t for t, _ in snaps]
    cap = cv2.VideoCapture(str(d / "procta_demo.mp4"))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    raw = d / "demo_raw.avi"
    out = None
    cache = {}
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        t = i / fps
        i += 1
        k = max(0, bisect.bisect_right(times, t) - 1)
        if k not in cache:
            img = cv2.imread(str(snaps[k][1]))
            h = int(img.shape[0] * W / img.shape[1])
            cache = {k: cv2.resize(img, (W, h), interpolation=cv2.INTER_AREA)}
        hud = cache[k]
        bar = np.zeros((34, W, 3), np.uint8)
        cv2.putText(bar, f"PROCTA - Unitree G1 patrol, condition C (active re-observation)   t = {t:5.1f} s", (12, 23),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 1, cv2.LINE_AA)
        both = np.vstack([bar, frame, hud])
        if both.shape[0] % 2:
            both = both[:-1]
        if out is None:
            out = cv2.VideoWriter(str(raw), cv2.VideoWriter_fourcc(*"MJPG"), fps, (both.shape[1], both.shape[0]))
        out.write(both)
    out.release()
    import imageio_ffmpeg
    final = d / "procta_demo_final.mp4"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(raw), "-vcodec", "libx264",
                    "-crf", "26", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(final)],
                   check=True)
    raw.unlink()
    print(f"-> {final} ({final.stat().st_size // 1_000_000} MB, {i / fps:.0f} s)")


if __name__ == "__main__":
    sys.exit(main())
