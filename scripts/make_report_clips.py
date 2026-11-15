"""Short video clips of the published datasets for the progress report (results/report/clips/, local only).

  python scripts/make_report_clips.py

hussein_classes.mp4   3 s of each class of the Hussein et al. (2022) classroom dataset, labelled
mendeley_poses.mp4    the five head poses of the Mendeley online-exam dataset, labelled
hussein_explained.mp4 PROCTA on one classroom clip (copied from results/eval/hussein/clips)
"""

import glob
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/report/clips"
HUSSEIN = Path(r"C:/Users/Ar/Downloads/archive (2)/Dataset_cheating")
MENDELEY = Path(r"C:/Users/Ar/Downloads/Cheating Scenario Dataset in Online Exam/Cheating Scenario Dataset in Online Exam")
W, H, FPS = 960, 540, 24


def label(img, text, sub=""):
    cv2.rectangle(img, (0, 0), (W, 64 if sub else 44), (20, 20, 20), -1)
    cv2.putText(img, text, (16, 31), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
    if sub:
        cv2.putText(img, sub, (16, 56), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1, cv2.LINE_AA)
    return img


def encode(frames_dir, out):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frames_dir / "%05d.jpg"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26", "-movflags", "+faststart", str(out)],
                   check=True)


def write_frames(frames, name):
    tmp = OUT / f"_{name}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for i, f in enumerate(frames):
        cv2.imwrite(str(tmp / f"{i:05d}.jpg"), f, [cv2.IMWRITE_JPEG_QUALITY, 88])
    encode(tmp, OUT / f"{name}.mp4")
    shutil.rmtree(tmp)


def hussein():
    classes = [("v_c1_s3", "Using a phone", "label: cheating (phone), left student"),
               ("v_c2_s1_s2", "Passing exam papers", "label: cheating (exchange), both students"),
               ("v_c3_s1", "Looking at a neighbour's paper", "label: cheating (looking), left student"),
               ("v_c4_s1", "Using a cheat sheet", "label: cheating (cheat sheet) - not a PROCTA event"),
               ("v_c5_s1_s2", "Not cheating", "label: normal - every alert here is a false alert")]
    frames = []
    for clip, title, sub in classes:
        cap = cv2.VideoCapture(str(HUSSEIN / f"{clip}.MOV"))
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n // 2 - FPS * 2))
        for _ in range(FPS * 4):
            ok, f = cap.read()
            if not ok:
                break
            frames.append(label(cv2.resize(f, (W, H)), title, f"Hussein et al. (2022), clip {clip}: {sub}"))
    write_frames(frames, "hussein_classes")


def mendeley():
    poses = [(1, "Facing the screen"), (13, "Head up"), (25, "Head down"), (37, "Head turned (side A)"),
             (49, "Head turned (side B)")]
    frames = []
    for sc, title in poses:
        fs = sorted(glob.glob(str(MENDELEY / f"Scenario {sc}" / "*.jpg")))
        step = max(1, len(fs) // (FPS * 3))
        for p in fs[::step][: FPS * 3]:
            im = cv2.imread(p)
            frames.append(label(cv2.resize(im, (W, H)), title, f"Mendeley Cheating Scenario dataset, scenario {sc}"))
    write_frames(frames, "mendeley_poses")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    hussein()
    mendeley()
    src = ROOT / "results/eval/hussein/clips/v_c3_s7_explained.mp4"
    if src.exists():
        shutil.copy(src, OUT / "hussein_explained.mp4")
    for p in sorted(OUT.glob("*.mp4")):
        print(f"{p.name}: {p.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
