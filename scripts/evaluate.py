"""Event-level evaluation, one results table per dataset (handoff section 6).

  python scripts/evaluate.py --manifest results/eval/manifest.csv      # any datasets
  python scripts/evaluate.py --webots results/sim_exp                  # build the manifest from a Webots experiment

Manifest CSV: dataset,session,config,labels,alerts,duration_s
  labels  common label file (procta/labels.py); alerts: the pipeline's alerts CSV for that config.
Output: <out>/<dataset>.md + <dataset>.csv, and <out>/results.md with every dataset (never pooled).
"""

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from procta import event_eval as E  # noqa: E402
from procta.adapters import procta_gt  # noqa: E402
from procta.labels import read_alerts, read_labels, write_labels  # noqa: E402

MANIFEST_COLS = ["dataset", "session", "config", "labels", "alerts", "duration_s"]
WEBOTS_CONFIGS = {"frame": "B0 frame-level", "temporal": "B1+B3 temporal + consolidation",
                  "procta": "B3 full PROCTA (+ context)"}


def webots_manifest(exp_dir, out):
    """results/sim_exp/s<seed>/ -> common labels + manifest rows (one per exam and rule)."""
    exp_dir = Path(exp_dir)
    name = f"webots_{exp_dir.name}"
    rows = []
    for d in sorted(exp_dir.glob("s*")):
        gts = list(d.glob("gt_*.csv"))
        if not gts or not (d / "alerts_procta.csv").exists():
            continue
        scn = next(d.glob("scenario_*.json"), None)
        dur = json.loads(scn.read_text(encoding="utf-8")).get("duration", 120) if scn else 120
        lab = write_labels(out / "labels" / name / f"{d.name}.csv", procta_gt.read(gts[0]))
        rules = dict(WEBOTS_CONFIGS)
        if (d / "alerts_ahmad.csv").exists():
            rules = {"frame": rules["frame"], "ahmad": "Ahmad & Refik peek rule (published)", **{k: v for k, v in rules.items() if k != "frame"}}
        for rule, cfg in rules.items():
            rows.append({"dataset": name, "session": d.name, "config": cfg, "labels": str(lab),
                         "alerts": str(d / f"alerts_{rule}.csv"), "duration_s": dur})
    return rows


def evaluate_manifest(rows, out, n_boot=2000, tolerance_s=2.0):
    by_ds = {}
    for r in rows:
        by_ds.setdefault(r["dataset"], {}).setdefault(r["config"], []).append(r)
    out.mkdir(parents=True, exist_ok=True)
    md = ["# Event-level results per dataset", "",
          "Matching: same student and event, alert interval overlaps the label +-2 s, each event matched once; "
          "further alerts on it are duplicates. Look-alike labels are never targets.", ""]
    summary = {}
    for ds, cfgs in by_ds.items():
        table, ci = {}, {}
        for cfg, sess in cfgs.items():
            scored = [{"scores": E.score_session(read_labels(s["labels"]), read_alerts(s["alerts"]), tolerance_s),
                       "duration_s": float(s["duration_s"])} for s in sess]
            table[cfg] = E.summarize(scored)
            ci[cfg] = E.bootstrap(scored, n=n_boot) if len(scored) > 1 and n_boot else {}
        text = E.to_markdown(f"{ds} ({len(next(iter(cfgs.values())))} sessions)", table, ci, list(cfgs))
        (out / f"{ds}.md").write_text(text, encoding="utf-8")
        with open(out / f"{ds}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["config", "event", "alerts", "matched", "duplicates", "false", "events", "detected",
                        "precision", "recall", "false_per_hour", "duplicates_per_match", "delay_median_s",
                        "delay_p90_s", "lookalikes", "lookalikes_flagged", "hours"])
            for cfg, t in table.items():
                for ev, m in t.items():
                    w.writerow([cfg, ev] + [m[k] for k in ("alerts", "matched", "duplicates", "false", "events",
                                                           "detected", "precision", "recall", "false_per_hour",
                                                           "duplicates_per_match", "delay_median_s", "delay_p90_s",
                                                           "lookalikes", "lookalikes_flagged", "hours")])
        md.append(text)
        summary[ds] = {c: {**t["ALL"], "ci95": ci[c]} for c, t in table.items()}
    (out / "results.md").write_text("\n".join(md), encoding="utf-8")
    (out / "results.json").write_text(json.dumps(summary, indent=1, default=float), encoding="utf-8")
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", help="manifest CSV (dataset,session,config,labels,alerts,duration_s)")
    ap.add_argument("--webots", nargs="*", default=[], help="Webots experiment dirs (results/sim_exp ...)")
    ap.add_argument("--out", default="results/eval")
    ap.add_argument("--tolerance", type=float, default=2.0)
    ap.add_argument("--bootstrap", type=int, default=2000)
    a = ap.parse_args()
    out = ROOT / a.out
    rows = []
    if a.manifest:
        with open(a.manifest, newline="", encoding="utf-8") as f:
            rows += list(csv.DictReader(f))
    for d in a.webots:
        rows += webots_manifest(ROOT / d, out)
    if not rows:
        ap.error("nothing to evaluate: give --manifest and/or --webots")
    with open(out / "manifest.csv" if out.exists() else (out.mkdir(parents=True) or out / "manifest.csv"),
              "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, MANIFEST_COLS)
        w.writeheader()
        w.writerows(rows)
    s = evaluate_manifest(rows, out, a.bootstrap, a.tolerance)
    for ds, cfgs in s.items():
        print(ds)
        for c, m in cfgs.items():
            print(f"  {c:34s} P {E.fmt(m['precision'])}  R {E.fmt(m['recall'])}  FA/h {E.fmt(m['false_per_hour'], 1)}"
                  f"  dup {E.fmt(m['duplicates_per_match'])}  delay {E.fmt(m['delay_median_s'], 1)} s")
    print(f"-> {out / 'results.md'}")


if __name__ == "__main__":
    main()
