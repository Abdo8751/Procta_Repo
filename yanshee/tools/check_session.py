"""
Check a recorded session right after it ends, so you know at once whether it must be redone.

  python tools/check_session.py sessions/T1_20261210-140000

REDO  something essential is missing (video, frames, observations, meta) or the session is too short
WARN  usable, but look at it (fewer ground-truth events than the script, no script, long gaps,
      camera reconnects, head errors)
OK    everything is there
launch.py runs this automatically at the end of every recorded session.
"""
import csv
import json
import sys
from pathlib import Path

REQUIRED = ["video.mp4", "frames.csv", "meta.json", "gt.csv", "health.csv", "conditions.csv"]
MIN_MINUTES = 1.0
LONG_GAP_S = 2.0


def _rows(p):
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def check(session_dir, min_minutes=MIN_MINUTES):
    d = Path(session_dir)
    redo, warn, info = [], [], []
    meta = json.loads((d / "meta.json").read_text()) if (d / "meta.json").exists() else {}
    record_only = bool(meta.get("args", {}).get("record_only"))
    cfg = meta.get("args", {}).get("config", "B3")

    for name in REQUIRED + ([] if record_only else ["observations.csv", "alerts_%s.csv" % cfg]):
        p = d / name
        if not p.exists():
            (redo if name in ("video.mp4", "frames.csv", "meta.json", "observations.csv") else warn).append(
                "missing %s" % name)
        elif p.stat().st_size == 0:
            redo.append("empty %s" % name)
    if (d / "observations.csv").exists() and len(_rows(d / "observations.csv")) == 0 and not record_only:
        warn.append("observations.csv has no people in it: was anybody in view?")

    frames = _rows(d / "frames.csv")
    if frames:
        length = float(frames[-1]["t"]) - float(frames[0]["t"])
        moving = sum(int(r["moving"]) for r in frames)
        info.append("length %.1f min, %d frames (%.1f fps), %d%% skipped while the head moved"
                    % (length / 60, len(frames), len(frames) / max(length, 1e-6), 100 * moving / len(frames)))
        if length < min_minutes * 60:
            redo.append("session is only %.1f min long" % (length / 60))

    gt = _rows(d / "gt.csv")
    script = _rows(d / "script.csv")
    if not script:
        if meta.get("script"):
            warn.append("script %s was given but not copied into the session" % meta["script"])
        else:
            info.append("no script file: ground truth = your key presses only")
    elif len(gt) < len(script):
        warn.append("ground truth: %d events logged, script has %d lines (missed key presses?)" % (len(gt), len(script)))
    info.append("ground truth: %d events logged%s" % (len(gt), "" if not script else ", script lines: %d" % len(script)))

    health = _rows(d / "health.csv")
    gaps = [float(r["value"]) for r in health if r["kind"] == "frame_gap"]
    long_gaps = [g for g in gaps if g >= LONG_GAP_S]
    reconnects = [r for r in health if r["kind"] == "camera_reconnect"]
    head_err = [r for r in health if r["kind"] == "head_error"]
    if long_gaps:
        warn.append("%d frame gaps >= %.0f s (longest %.1f s)" % (len(long_gaps), LONG_GAP_S, max(long_gaps)))
    if reconnects:
        warn.append("camera stream reconnected %d time(s)" % len(reconnects))
    if head_err:
        warn.append("%d head command error(s)" % len(head_err))
    info.append("frame gaps > 0.5 s: %d%s" % (len(gaps), "" if not gaps else " (longest %.1f s)" % max(gaps)))
    conds = _rows(d / "conditions.csv")
    if conds:
        info.append("condition markers: %d" % len(conds))
    info.append("split %s | scan %s | lighting %s | position %s" % (
        meta.get("split", "?"), meta.get("scan", "?"), meta.get("lighting", "?"), meta.get("position", "?")))

    status = "REDO" if redo else ("WARN" if warn else "OK")
    return {"session": str(d), "status": status, "redo": redo, "warn": warn, "info": info}


BIG = {
    "OK": [" ###   #   # ", "#   #  #  #  ", "#   #  ###   ", "#   #  #  #  ", " ###   #   # "],
    "WARN": ["#   #   ###   ####   #   # ", "#   #  #   #  #   #  ##  # ", "# # #  #####  ####   # # # ",
             "## ##  #   #  #  #   #  ## ", "#   #  #   #  #   #  #   # "],
    "REDO": ["####   #####  ####    ###  ", "#   #  #      #   #  #   # ", "####   ####   #   #  #   # ",
             "#  #   #      #   #  #   # ", "#   #  #####  ####    ###  "],
}


def banner(result):
    print("\n" + "=" * 60)
    for line in BIG[result["status"]]:
        print("    " + line)
    print("=" * 60)
    print("Session check: %s   (%s)" % (result["status"], result["session"]))
    for m in result["redo"]:
        print("  REDO: " + m)
    for m in result["warn"]:
        print("  WARN: " + m)
    for m in result["info"]:
        print("        " + m)
    if result["status"] == "REDO":
        print("  -> record this session again.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    worst = "OK"
    for s in sys.argv[1:]:
        r = check(s)
        banner(r)
        worst = max(worst, r["status"], key=["OK", "WARN", "REDO"].index)
    sys.exit({"OK": 0, "WARN": 0, "REDO": 1}[worst])
