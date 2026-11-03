"""Simple results dashboard (one self-contained HTML page) from summary.json.

  python sim/tools/sim_dashboard.py [--dir results/sim_eval] [--image results/sim_phase4/phase4_display.jpg]
-> <dir>/dashboard.html
"""

import argparse
import base64
import html
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGETS = (("phone_in_hand", "Phone in hand"), ("head_turned", "Head turned to a neighbour"),
           ("material_exchange", "Paper passed"))
DESCR = {"S": "Static front camera, temporal confirmation", "A": "Robot {how}, alert on every detection",
         "B": "Robot {how}, temporal confirmation + merging",
         "C": "B + looks at what it spots, walks to far events through the aisles"}
HOW = {"overview": "watches the hall from the front", "patrol": "patrols the aisles"}
e = html.escape


def pct(x):
    return "–" if x is None else f"{x * 100:.0f}%"


def num(x, n=1):
    return "–" if x is None else f"{x:.{n}f}"


def bars(title, unit, rows, vmax=None, fmt=pct, note=""):
    """Single-series horizontal bar chart in plain HTML (one hue; conditions labelled on the axis)."""
    vals = [v for _, v in rows if v is not None]
    vmax = vmax or (max(vals) if vals else 1) or 1
    out = []
    for label, v in rows:
        w = 0 if v is None else max(1.5, 100 * v / vmax)
        out.append(f'<div class="brow" title="{e(label)}: {fmt(v)} {unit}"><span class="blab">{e(label)}</span>'
                   f'<span class="btrack"><span class="bfill" style="width:{w:.1f}%"></span></span>'
                   f'<span class="bval">{fmt(v)}</span></div>')
    return (f'<figure class="card chart"><figcaption><b>{e(title)}</b><span>{e(note)}</span></figcaption>'
            + "".join(out) + "</figure>")


def page(res, image_b64, v1=None, other=None):
    conds = res["conditions"]
    strat = next((conds[c]["robot"].get("strategy", "patrol") for c in conds if conds[c]["robot"]), "patrol")
    how = HOW.get(strat, strat)
    order = [c for c in ("S", "A", "B", "C") if c in conds]
    allm = {c: conds[c]["metrics"]["ALL"] for c in order}
    label = {c: f"{c} · {conds[c]['name']}" for c in order}
    n_seeds = len(res["seeds"])
    tiles = "".join(
        f'<div class="card tile"><div class="cond">{c}</div><div class="cname">{e(DESCR[c].format(how=how))}</div>'
        f'<div class="kpis"><div><span class="big">{pct(allm[c]["recall"])}</span><span class="lbl">events caught</span></div>'
        f'<div><span class="big">{pct(allm[c]["precision"])}</span><span class="lbl">alerts correct</span></div>'
        f'<div><span class="big">{num(allm[c]["false_alerts_per_hour"], 0)}</span><span class="lbl">false alerts / hour</span></div></div>'
        f'<div class="foot">{allm[c]["detected"]} of {allm[c]["target_episodes"]} events · {allm[c]["alerts"]} alerts '
        f'({allm[c]["false_alerts"]} false)</div></div>' for c in order)
    charts = (bars("Events caught (recall)", "", [(label[c], allm[c]["recall"]) for c in order], vmax=1,
                   note="share of the scripted target events that got a correct alert")
              + bars("Alerts that were correct (precision)", "", [(label[c], allm[c]["precision"]) for c in order], vmax=1,
                     note="share of alerts with the right event and the right seat")
              + bars("False alerts per hour", "per hour", [(label[c], allm[c]["false_alerts_per_hour"]) for c in order],
                     fmt=lambda v: num(v, 0), note="reviews the invigilator would waste"))
    ev_rows = "".join(
        f"<tr><td>{e(name)}</td>" + "".join(
            (lambda m: f'<td>{m["detected"]} / {m["target_episodes"]}<small>{pct(m["recall"])}</small></td>' if m else "<td>–</td>")(
                conds[c]["metrics"].get(ev)) for c in order) + "</tr>" for ev, name in TARGETS)
    look_rows = "".join(
        f"<tr><td>{e(name)}</td>" + "".join(f"<td>{conds[c]['lookalike_false_alarms'].get(k, 0)}</td>" for c in order) + "</tr>"
        for k, name in (("calculator", "Calculator (allowed)"), ("clock", "Looking at the clock"),
                        ("glance", "Short glance (< 2 s)"), ("authorised_exchange", "Paper to the invigilator")))
    detail_rows = "".join(
        f"<tr><td>{label[c]}</td><td>{allm[c]['alerts']}</td><td>{allm[c]['true_alerts']}</td><td>{allm[c]['false_alerts']}</td>"
        f"<td>{num(allm[c]['mean_latency_s'])} s</td><td>{allm[c]['duplicate_alerts']}</td></tr>" for c in order)
    robot = [c for c in order if conds[c]["robot"]]
    robot_rows = "".join(
        f"<tr><td>{label[c]}</td><td>{conds[c]['robot']['distance_walked_m']} m</td>"
        f"<td>{conds[c]['robot']['reobservations']} ({conds[c]['robot']['reobservations_confirmed']} confirmed)</td>"
        f"<td>{conds[c]['robot'].get('looks', 0) + conds[c]['robot'].get('pauses', 0)} / {conds[c]['robot']['dwell_extensions']}</td>"
        f"<td>{conds[c]['robot']['blocked_recoveries']} of {conds[c]['robot']['blocked_aisles']}</td>"
        f"<td>{' · '.join(f'{v:.0f}' for v in conds[c]['robot']['observation_s_per_seat_by_row'].values())}</td></tr>"
        for c in robot)
    cmp = ""
    if other:
        oc = other["conditions"]
        ostrat = next((oc[c]["robot"].get("strategy", "patrol") for c in oc if oc[c]["robot"]), "patrol")
        rows_c = ""
        for c in ("A", "B", "C"):
            if c in conds and c in oc:
                a, b = conds[c]["metrics"]["ALL"], oc[c]["metrics"]["ALL"]
                rows_c += (f"<tr><td>{label[c]}</td><td>{a['detected']} / {a['target_episodes']}<small>{pct(a['recall'])}</small></td>"
                           f"<td>{pct(a['precision'])}</td><td>{num(a['false_alerts_per_hour'], 0)}</td>"
                           f"<td>{b['detected']} / {b['target_episodes']}<small>{pct(b['recall'])}</small></td>"
                           f"<td>{pct(b['precision'])}</td><td>{num(b['false_alerts_per_hour'], 0)}</td></tr>")
        cmp = (f'<section class="card"><h2>Robot strategy: {e(strat)} vs {e(ostrat)}</h2>'
               f'<p class="muted">Same exams, same decision code. {e(strat).capitalize()}: {e(HOW.get(strat, strat))}; '
               f'{e(ostrat)}: {e(HOW.get(ostrat, ostrat))}.</p><div class="wrap"><table>'
               f'<tr><th>Condition</th><th>{e(strat)}: caught</th><th>correct</th><th>false / h</th>'
               f'<th>{e(ostrat)}: caught</th><th>correct</th><th>false / h</th></tr>{rows_c}</table></div></section>')
    img = (f'<figure class="card"><img src="data:image/jpeg;base64,{image_b64}" alt="In-simulation display: camera view '
           f'with detections, confirmation bars, alerts, robot state and hall map"><figcaption>In-simulation display '
           f'(condition C): an alert being confirmed, then the robot re-routing around a bag in the aisle.</figcaption></figure>'
           if image_b64 else "")
    v1_note = ""
    if v1 and "C" in v1.get("conditions", {}):
        m = v1["conditions"]["C"]["metrics"]["ALL"]
        v1_note = (f"<li>Patrol strategy history: a first version of C (it only paused for far or low-confidence candidates) caught "
                   f"{m['detected']} of {m['target_episodes']} events ({pct(m['recall'])}, precision {pct(m['precision'])}) "
                   "on the same test seeds. The pause-when-leaving rule shown here was then tuned on seeds 1-3 only. "
                   "That first batch also re-detected an already-known bag repeatedly; this was fixed and A, B and C "
                   "were re-run.</li>")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>PROCTA Simulation Results</title>
<style>
:root {{ --bg:#f6f6f4; --surface:#fcfcfb; --ink:#0b0b0b; --ink2:#52514e; --line:#e2e1dc; --bar:#2a78d6; --track:#ecebe7; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --bg:#121211; --surface:#1a1a19; --ink:#f0efec; --ink2:#c3c2b7; --line:#2e2e2b; --bar:#3987e5; --track:#262624; color-scheme:dark; }} }}
:root[data-theme="dark"] {{ --bg:#121211; --surface:#1a1a19; --ink:#f0efec; --ink2:#c3c2b7; --line:#2e2e2b; --bar:#3987e5; --track:#262624; color-scheme:dark; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:16px/1.55 "Segoe UI", system-ui, -apple-system, sans-serif; }}
main {{ max-width:1080px; margin:0 auto; padding:28px 16px 60px; display:grid; gap:22px; }}
h1 {{ font-size:28px; margin:0; }} h2 {{ font-size:19px; margin:6px 0 0; }}
.sub {{ color:var(--ink2); margin:4px 0 0; max-width:75ch; }}
.card {{ background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:16px 18px; margin:0; }}
.tiles {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(230px, 1fr)); gap:14px; }}
.cond {{ font-size:26px; font-weight:700; }} .cname {{ color:var(--ink2); font-size:14px; min-height:42px; }}
.kpis {{ display:grid; grid-template-columns:repeat(3, 1fr); gap:6px; margin-top:8px; }}
.big {{ display:block; font-size:24px; font-weight:650; font-variant-numeric:tabular-nums; }}
.lbl {{ display:block; font-size:12px; color:var(--ink2); line-height:1.25; }}
.foot {{ margin-top:10px; font-size:13px; color:var(--ink2); }}
.charts {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(320px, 1fr)); gap:14px; }}
figcaption {{ display:grid; gap:2px; margin-bottom:8px; }} figcaption span {{ color:var(--ink2); font-size:13px; }}
.brow {{ display:grid; grid-template-columns:minmax(90px, 38%) 1fr 48px; gap:10px; align-items:center; margin:9px 0; font-size:14px; }}
.blab {{ color:var(--ink2); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.btrack {{ background:var(--track); border-radius:4px; height:16px; overflow:hidden; }}
.bfill {{ display:block; height:100%; background:var(--bar); border-radius:4px; }}
.bval {{ text-align:right; font-weight:600; font-variant-numeric:tabular-nums; }}
.wrap {{ overflow-x:auto; }}
table {{ border-collapse:collapse; width:100%; font-size:14.5px; font-variant-numeric:tabular-nums; }}
th, td {{ text-align:left; padding:8px 10px; border-bottom:1px solid var(--line); vertical-align:top; }}
th {{ color:var(--ink2); font-weight:600; font-size:13px; }} td small {{ display:block; color:var(--ink2); font-size:12px; }}
img {{ width:100%; border-radius:8px; display:block; }}
ul {{ margin:6px 0 0; padding-left:20px; }} li {{ margin:3px 0; max-width:80ch; }}
.muted {{ color:var(--ink2); font-size:14px; }}
</style></head><body><main>
<header><h1>PROCTA in simulation: does an active robot catch more?</h1>
<p class="sub">A Unitree G1 watches a simulated exam hall with 30 students. Each condition watched the same {n_seeds}
scripted 4-minute exams (test seeds {", ".join(map(str, res["seeds"]))}), each with 10 target events (phone in hand, head
turned to a neighbour's desk, paper passed) and about 10 harmless lookalikes. An alert counts as correct only if
both the event and the seat are right. Generated {date.today():%d %b %Y}.</p></header>
<section class="tiles">{tiles}</section>
<section class="charts">{charts}</section>
<section class="card"><h2>Which events were caught</h2><div class="wrap"><table>
<tr><th>Event</th>{"".join(f"<th>{label[c]}</th>" for c in order)}</tr>{ev_rows}</table></div></section>
<section class="card"><h2>False alarms from harmless lookalikes</h2>
<p class="muted">Alerts raised while a student did something allowed that looks similar.</p><div class="wrap"><table>
<tr><th>Lookalike</th>{"".join(f"<th>{c}</th>" for c in order)}</tr>{look_rows}</table></div></section>
<section class="card"><h2>Alert details</h2><div class="wrap"><table>
<tr><th>Condition</th><th>Alerts</th><th>Correct</th><th>False</th><th>Delay after event start</th><th>Duplicates</th></tr>
{detail_rows}</table></div></section>
<section class="card"><h2>What the robot did</h2><div class="wrap"><table>
<tr><th>Condition</th><th>Walked / exam</th><th>Walks to a better view</th><th>Looks / dwell extensions</th><th>Blocked aisle recovered</th><th>Seconds watched per seat, rows 1–5</th></tr>
{robot_rows}</table></div><p class="muted">Distance is the mean per exam; the other counts are totals over all exams.</p></section>
{cmp}
{img}
<section class="card"><h2>How to read this</h2><ul>
<li>Perception is the simulated sensor (Webots line-of-sight recognition plus a noise model with distance-dependent,
bursty misses and false-positive bursts). Real YOLO detectors did not find the simulated phones, so absolute numbers
describe this simulation, not a real exam hall.</li>
<li>The decision layer is the unchanged PROCTA code (3-second temporal confirmation and event merging); only the
camera position (static vs. patrolling robot) and the robot's behaviour differ between conditions.</li>
<li>{n_seeds} exams per condition is a small sample: differences of one or two events are within chance.</li>
<li>Noise model and patrol settings were tuned on separate seeds (1–5); these results use the test seeds only.</li>
{v1_note}
</ul></section>
</main></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/sim_eval")
    ap.add_argument("--image", default="results/sim_phase4/phase4_display.jpg")
    ap.add_argument("--compare", default="results/sim_eval_patrol/summary.json", help="second strategy (optional)")
    args = ap.parse_args()
    d = ROOT / args.dir
    res = json.loads((d / "summary.json").read_text(encoding="utf-8"))
    img = ROOT / args.image
    b64 = base64.b64encode(img.read_bytes()).decode() if img.exists() else ""
    v1p = ROOT / "results/sim_archive/eval_patrol_v0/summary_v1.json"
    v1 = json.loads(v1p.read_text(encoding="utf-8")) if v1p.exists() else None
    cp = ROOT / args.compare
    other = json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else None
    (d / "dashboard.html").write_text(page(res, b64, v1, other), encoding="utf-8")
    print(f"-> {d / 'dashboard.html'}")


if __name__ == "__main__":
    main()
