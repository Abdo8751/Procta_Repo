"""What the invigilator decided on the phone, per rule (B0 frame-level vs B3 PROCTA) and event type.

  python scripts/decision_summary.py                    # every session in sessions/
  python scripts/decision_summary.py --sessions <tok1> <tok2>
  ->  results/decisions_summary.md and .json

Per rule and event: alerts shown, decided, % OK ("valid, I'm checking") and % Ignore ("false alert") of the
decided ones, median time-to-decision, and alerts per hour shown to the invigilator.
Hours: a session that ran one rule counts from its start to its end (or its last alert / decision if it was
not ended). A session with several rules (e.g. a demo) counts each rule from its first to its last alert, which
underestimates the time - run B0 and B3 as separate sessions for the thesis numbers.
Only real taps are counted; alerts of the demo stream (config "demo") are left out unless --include-demo.
"""

import argparse
import json
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORDER = ["B0", "B1", "temporal", "B3"]


def ts(s):
    return datetime.fromisoformat(s) if s else None


def load(root, tokens=None, include_demo=False):
    rows, hours = [], defaultdict(float)
    for d in sorted(Path(root).glob("*")):
        if not (d / "session.json").exists() or (tokens and d.name not in tokens):
            continue
        s = json.loads((d / "session.json").read_text(encoding="utf-8"))
        alerts = [a for a in json.loads((d / "alerts.json").read_text(encoding="utf-8"))
                  if include_demo or a.get("config") != "demo"]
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
                    "median_time_to_decision_s": round(statistics.median(ttd), 1) if ttd else None,
                    "alerts_per_hour": round(len(al) / h, 1) if h else None, "hours": round(h, 3) if h else None})
    return out


def markdown(summary):
    f = lambda v, u="": "–" if v is None else f"{v}{u}"   # noqa: E731
    lines = ["# Invigilator decisions on the phone dashboard", "",
             "| Rule | Event | Alerts shown | Decided | OK | Ignore | Median time to decide | Alerts / hour |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for r in summary:
        ev = "**all**" if r["event"] == "all" else r["event"]
        lines.append(f"| {r['config']} | {ev} | {r['alerts']} | {r['decided']} | {f(r['ok_pct'], ' %')} | "
                     f"{f(r['ignore_pct'], ' %')} | {f(r['median_time_to_decision_s'], ' s')} | {f(r['alerts_per_hour'])} |")
    lines += ["", "OK = the invigilator judged the alert valid and went to check; Ignore = a false alert. "
              "Percentages are of the decided alerts. Only real taps are counted."]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(ROOT / "sessions"))
    ap.add_argument("--sessions", nargs="*", help="only these session tokens")
    ap.add_argument("--include-demo", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "results" / "decisions_summary"))
    a = ap.parse_args()
    rows, hours = load(a.root, set(a.sessions) if a.sessions else None, a.include_demo)
    if not rows:
        print("no alerts in the chosen sessions yet")
        return
    s = summarize(rows, hours)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out + ".json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    Path(a.out + ".md").write_text(markdown(s), encoding="utf-8")
    print(markdown(s))


if __name__ == "__main__":
    main()
