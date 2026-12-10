"""What the invigilator decided on the phone dashboard, per configuration and event type.

  python decision_summary.py                         # every dashboard session in dashboard_sessions/
  python decision_summary.py --sessions <tok1> <tok2>
  ->  results/decisions_summary.md and .json

Per configuration and event: alerts shown, decided, % OK ("valid, I'm checking") and % Ignore
("false alarm") of the decided ones, false alarms per hour (Ignore taps / hour), median time to
decide, and alerts per hour shown to the invigilator. (Ported from the original PROCTA.)
The phone only shows B2/B3; the comparison with the frame-level baseline B0 comes from the same
recording:  python replay.py sessions/<name>_<time> --configs B0 B1 B2 B3  then  python evaluate.py ...
Hours: a dashboard session counts from its start to its end (or its last alert / decision).
"""
import argparse
import json
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORDER = ["B0", "B1", "B2", "B3"]


def ts(s):
    return datetime.fromisoformat(s) if s else None


def load(root, tokens=None):
    rows, hours = [], defaultdict(float)
    for d in sorted(Path(root).glob("*")):
        if not (d / "session.json").exists() or (tokens and d.name not in tokens):
            continue
        s = json.loads((d / "session.json").read_text(encoding="utf-8"))
        alerts = json.loads((d / "alerts.json").read_text(encoding="utf-8"))
        if not alerts:
            continue
        configs = {a.get("config") or "?" for a in alerts}
        if len(configs) == 1:
            end = ts(s.get("ended")) or max(ts(a.get("decided")) or ts(a["created"]) for a in alerts)
            hours[configs.pop()] += max((end - ts(s["created"])).total_seconds(), 1) / 3600
        else:
            for c in configs:
                t = [ts(a["created"]) for a in alerts if (a.get("config") or "?") == c]
                hours[c] += max((max(t) - min(t)).total_seconds(), 60) / 3600
        rows += [{**a, "session": s["name"], "token": d.name} for a in alerts]
    return rows, dict(hours)


def summarize(rows, hours):
    groups = defaultdict(list)
    for a in rows:
        groups[(a.get("config") or "?", a.get("event") or "?")].append(a)
        groups[(a.get("config") or "?", "all")].append(a)
    out = []
    for (cfg, ev), al in sorted(groups.items(), key=lambda kv: (ORDER.index(kv[0][0]) if kv[0][0] in ORDER else 9,
                                                                 kv[0][1] != "all", kv[0][1])):
        dec = [a for a in al if a.get("decision")]
        ok = sum(1 for a in dec if a["decision"] == "ok")
        ttd = [a["time_to_decision_s"] for a in dec if a.get("time_to_decision_s") is not None]
        h = hours.get(cfg)
        out.append({"config": cfg, "event": ev, "alerts": len(al), "decided": len(dec),
                    "ok_pct": round(100 * ok / len(dec), 1) if dec else None,
                    "ignore_pct": round(100 * (len(dec) - ok) / len(dec), 1) if dec else None,
                    "false_alarms_per_hour": round((len(dec) - ok) / h, 1) if h else None,
                    "median_time_to_decision_s": round(statistics.median(ttd), 1) if ttd else None,
                    "alerts_per_hour": round(len(al) / h, 1) if h else None, "hours": round(h, 3) if h else None})
    return out


def markdown(summary):
    f = lambda v, u="": "-" if v is None else f"{v}{u}"   # noqa: E731
    lines = ["# Invigilator decisions on the phone dashboard", "",
             "| Config | Event | Alerts shown | Decided | OK | Ignore (false alarm) | False alarms / hour "
             "| Median time to decide | Alerts / hour |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in summary:
        ev = "**all**" if r["event"] == "all" else r["event"]
        lines.append(f"| {r['config']} | {ev} | {r['alerts']} | {r['decided']} | {f(r['ok_pct'], ' %')} | "
                     f"{f(r['ignore_pct'], ' %')} | {f(r['false_alarms_per_hour'])} | "
                     f"{f(r['median_time_to_decision_s'], ' s')} | {f(r['alerts_per_hour'])} |")
    lines += ["", "OK = the invigilator judged the alert valid and went to check; Ignore = a false alarm. "
              "Percentages are of the decided alerts. The frame-level baseline (B0) is not shown on the phone: "
              "compare it on the same recording with replay.py + evaluate.py."]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(ROOT / "dashboard_sessions"))
    ap.add_argument("--sessions", nargs="*", help="only these session tokens")
    ap.add_argument("--out", default=str(ROOT / "results" / "decisions_summary"))
    a = ap.parse_args()
    rows, hours = load(a.root, set(a.sessions) if a.sessions else None)
    if not rows:
        print("no alerts in the chosen dashboard sessions yet")
        return
    s = summarize(rows, hours)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out + ".json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    Path(a.out + ".md").write_text(markdown(s), encoding="utf-8")
    print(markdown(s))


if __name__ == "__main__":
    main()
