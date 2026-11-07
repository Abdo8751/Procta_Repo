"""One self-contained HTML page with the experiment: question, setup, robot behaviour, results, failures.

  python sim/tools/exp_report.py                     # results/sim_exp/summary.json -> results/sim_exp/report.html
  python sim/tools/exp_report.py --dir results/sim_exp_tune

Run sim/tools/summarize_exp.py first. No external libraries: tables and inline SVG bars.
"""

import argparse
import html
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sim"))
import experiment as E  # noqa: E402

RULES = ("frame", "temporal", "procta")
NAME = {"frame": "Frame-level", "temporal": "Temporal only", "procta": "PROCTA"}
LONG = {"frame": "Frame-level (baseline): alert as soon as one frame shows the behaviour",
        "temporal": "Temporal only: the behaviour must last (phone 1.5 s, head turn 3 s, paper 1 s), one alert per student",
        "procta": "PROCTA = temporal + exam context: allowed objects and looks are ignored, a head turn only counts the 2nd time"}
SLOT = {"procta": "--s1", "frame": "--s2", "temporal": "--s3"}
ROLE_TXT = {"phone_once": "phone in the lap, once (12-20 s)", "phone_repeat": "phone in the lap 3 times (6-10 s each)",
            "head_repeat": "looks at the neighbour's desk 2 times (5-9 s)", "paper_pass": "passes a sheet to the neighbour (2.5-5 s)",
            "calculator": "calculator in the hand, 3 times", "hands_lap": "hands in the lap, no phone",
            "single_look": "looks at the neighbour's desk once", "clock": "looks at the wall clock",
            "glance": "short glance < 2 s", "handover": "hands the sheet to the invigilator"}


def esc(x):
    return html.escape(str(x))


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "-"


def bars(rows, fmt, unit="", log=False):
    """Horizontal bars, one per rule, direct value labels. rows: [(rule, value)]."""
    w, lab, h, gap = 400, 104, 26, 10
    vmax = max([v for _, v in rows] + [1e-9])
    scale = (lambda v: math.log10(1 + v) / math.log10(1 + vmax)) if log else (lambda v: v / vmax)
    out = [f'<svg viewBox="0 0 {w} {len(rows) * (h + gap)}" role="img" class="bars">']
    for i, (r, v) in enumerate(rows):
        y = i * (h + gap)
        bw = max(2.0, (w - lab - 90) * scale(v)) if v > 0 else 0
        out.append(f'<text x="0" y="{y + h * 0.68}" class="lab">{esc(NAME[r])}</text>')
        if bw:
            out.append(f'<rect x="{lab}" y="{y}" width="{bw:.1f}" height="{h}" rx="4" fill="var({SLOT[r]})">'
                       f'<title>{esc(NAME[r])}: {fmt(v)}{unit}</title></rect>')
        out.append(f'<text x="{lab + bw + 8:.1f}" y="{y + h * 0.68}" class="val">{fmt(v)}{unit}</text>')
    out.append("</svg>")
    return "".join(out)


def table(head, rows, cls=""):
    t = [f'<div class="tw"><table class="{cls}"><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>"]
    for r in rows:
        t.append("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>")
    return "".join(t) + "</tbody></table></div>"


def timeline(base, seed, detail):
    """One exam: every role's rounds and each rule's alerts on that student."""
    import csv
    d = base / f"s{seed}"
    gt = list(csv.DictReader(open(d / f"gt_{seed}.csv", encoding="utf-8")))
    meta = json.loads((d / f"scenario_{seed}.json").read_text(encoding="utf-8"))["meta"]
    al = {r: list(csv.DictReader(open(d / f"alerts_{r}.csv", encoding="utf-8"))) for r in RULES}
    roles = [r for r in meta["roles"]]
    W, L, rowh = 760, 210, 30
    x = lambda t: L + (W - L - 10) * t / E.DURATION_S  # noqa: E731
    out = [f'<svg viewBox="0 0 {W} {len(roles) * rowh + 30}" class="tl" role="img">']
    for t in range(0, int(E.DURATION_S) + 1, 20):
        out.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="0" y2="{len(roles) * rowh}" class="grid"/>'
                   f'<text x="{x(t):.1f}" y="{len(roles) * rowh + 16}" class="tick">{t}s</text>')
    for i, r in enumerate(roles):
        y = i * rowh
        seats = {r["seat"]} | ({r["partner"]} if r.get("partner") else set())
        out.append(f'<text x="0" y="{y + 19}" class="lab">{esc(r["seat"])} {"cheater" if r["cheater"] else "innocent"}: '
                   f'{esc(r["role"].replace("_", " "))}</text>')
        for g in gt:
            if seats & set(g["seat"].replace("+INV", "").split("+")) and (r["role"] in g["note"]):
                a, b = float(g["start_s"]), float(g["end_s"])
                out.append(f'<rect x="{x(a):.1f}" y="{y + 6}" width="{max(2, x(b) - x(a)):.1f}" height="16" rx="3" '
                           f'class="{"cheat" if r["cheater"] else "inno"}"><title>{esc(g["note"])} {a:.0f}-{b:.0f} s</title></rect>')
        for k, rule in enumerate(RULES):
            ts = [float(a["t_alert"]) for a in al[rule] if set(str(a["track_id"]).split("+")) & seats]
            for t in ts[:60]:
                out.append(f'<circle cx="{x(t):.1f}" cy="{y + 8 + k * 6}" r="2.6" fill="var({SLOT[rule]})">'
                           f'<title>{NAME[rule]} alert at {t:.1f} s</title></circle>')
    out.append("</svg>")
    return "".join(out)


def page(base, S):
    O, C = S["overall"], S["per_category"]
    seeds = S["seeds"]
    n_ex = len(seeds)
    tiles = []
    for r in RULES:
        a = O[r]
        lo, hi = a["caught_ci95"]
        tiles.append(f'<div class="tile"><div class="tname"><span class="sw" style="background:var({SLOT[r]})"></span>{NAME[r]}</div>'
                     f'<div class="big">{a["caught"]}/{a["incidents"]}</div><div class="sub">cheaters caught '
                     f'({100 * a["caught_rate"]:.0f}%, 95% CI {100 * lo:.0f}-{100 * hi:.0f}%)</div>'
                     f'<div class="big2">{a["false_per_exam"]:.1f}</div><div class="sub">false alerts per exam</div>'
                     f'<div class="big2">{a["innocents_flagged"]}/{a["innocents"]}</div><div class="sub">innocent students flagged</div></div>')
    cat_rows = []
    for c in E.CATEGORIES:
        if c in C:
            cat_rows.append([f"<b>{c}</b>"] + [f'{C[c][r]["caught"]}/{C[c][r]["incidents"]} caught &middot; '
                                               f'{C[c][r]["false_per_exam"]:.1f} false &middot; '
                                               f'{C[c][r]["innocents_flagged"]}/{C[c][r]["innocents"]} innocents' for r in RULES])
    role_rows = [[esc(ROLE_TXT[k])] + [f'{O[r]["per_role"].get(k, {}).get("caught", 0)}/{O[r]["per_role"].get(k, {}).get("of", 0)}'
                                       for r in RULES] for k in E.CHEATERS]
    inno_rows = [[esc(ROLE_TXT[k])] + [str(O[r]["innocent_roles_flagged"].get(k, 0)) for r in RULES] for k in E.INNOCENTS]
    causes = sorted({c for r in RULES for c in O[r]["false_causes"]}, key=lambda c: -O["frame"]["false_causes"].get(c, 0))
    cause_rows = [[esc(c)] + [str(O[r]["false_causes"].get(c, 0)) for r in RULES] for c in causes]
    rb = S["robot"]
    # the exam with the most PROCTA catches, for the timeline
    best = max(S["per_exam"], key=lambda e: (e["procta"]["caught"], -e["procta"]["false"]))
    tl = timeline(base, best["seed"], S["detail"])
    p = O["procta"]
    f = O["frame"]
    t = O["temporal"]
    title = "PROCTA experiment" + (" (tuning exams)" if "tune" in str(base) else "")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>
:root {{ color-scheme: light; --bg:#fcfcfb; --card:#ffffff; --ink:#0b0b0b; --ink2:#52514e; --ink3:#7a7974; --line:#e4e3df;
  --s1:#2a78d6; --s2:#eb6834; --s3:#1baf7a; --cheat:#e34948; --inno:#a9a8a2; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ color-scheme: dark; --bg:#1a1a19; --card:#232321; --ink:#f0efec;
  --ink2:#c3c2b7; --ink3:#97968d; --line:#3a3936; --s1:#3987e5; --s2:#d95926; --s3:#199e70; --cheat:#e66767; --inno:#6b6a64; }} }}
:root[data-theme="dark"] {{ color-scheme: dark; --bg:#1a1a19; --card:#232321; --ink:#f0efec; --ink2:#c3c2b7; --ink3:#97968d;
  --line:#3a3936; --s1:#3987e5; --s2:#d95926; --s3:#199e70; --cheat:#e66767; --inno:#6b6a64; }}
* {{ box-sizing: border-box; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif; }}
main {{ max-width: 1000px; margin: 0 auto; padding: 28px 16px 60px; }}
h1 {{ font-size: 26px; margin: 0 0 4px; }} h2 {{ font-size: 19px; margin: 34px 0 10px; }} h3 {{ font-size:15px; margin: 18px 0 6px; }}
p, li {{ color: var(--ink2); }} b, strong {{ color: var(--ink); }}
.rq {{ border-left: 3px solid var(--s1); padding: 6px 0 6px 14px; font-style: italic; color: var(--ink); margin: 14px 0; }}
.tiles {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(min(230px, 100%), 1fr)); gap: 12px; }}
.tile {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px 16px; }}
.tname {{ font-weight:600; display:flex; align-items:center; gap:8px; }} .sw {{ width:12px; height:12px; border-radius:3px; display:inline-block; }}
.big {{ font-size:30px; font-weight:700; margin-top:6px; font-variant-numeric: tabular-nums; }}
.big2 {{ font-size:22px; font-weight:650; margin-top:8px; font-variant-numeric: tabular-nums; }}
.sub {{ color:var(--ink3); font-size:13px; }}
.tw {{ overflow-x:auto; }} table {{ border-collapse: collapse; width:100%; font-size:14px; font-variant-numeric: tabular-nums; }}
th, td {{ text-align:left; padding:7px 10px; border-bottom:1px solid var(--line); vertical-align: top; }} th {{ color:var(--ink3); font-weight:600; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px 16px; margin:10px 0; }}
.grid2 {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(min(380px, 100%), 1fr)); gap: 12px; }}
svg {{ width:100%; height:auto; display:block; }} .bars .lab, .tl .lab {{ fill: var(--ink2); font-size: 13px; }}
.bars .val {{ fill: var(--ink); font-size: 13px; font-weight:600; }} .tl .tick {{ fill: var(--ink3); font-size: 11px; text-anchor: middle; }}
.tl .grid {{ stroke: var(--line); }} .tl .cheat {{ fill: var(--cheat); opacity:.35; }} .tl .inno {{ fill: var(--inno); opacity:.45; }}
.legend {{ display:flex; flex-wrap:wrap; gap:14px; font-size:13px; color:var(--ink2); margin:6px 0; }}
.steps li {{ margin: 4px 0; }} .note {{ font-size:13px; color: var(--ink3); }}
code {{ font: 13px ui-monospace, Consolas, monospace; }}
</style></head><body><main>
<h1>{esc(title)}: frame-level vs temporal vs PROCTA</h1>
<p class="note">{n_ex} exams (seeds {seeds[0]}-{seeds[-1]}{", never used while tuning" if seeds[0] >= 200 else ", tuning set"}), simulated in Webots with a Unitree G1. Generated by <code>sim/tools/exp_report.py</code>.</p>
<div class="rq">Research question: Can temporal and contextual analysis improve the reliable detection of predefined exam-room events compared with simple frame-level detection?</div>

<h2>What is compared</h2>
<p>The robot watches each exam <b>once</b>. Every camera frame goes to three decision rules side by side, so all three see exactly the same thing; only the rule differs.</p>
<ul class="steps"><li><span class="sw" style="background:var(--s2)"></span> <b>{esc(LONG["frame"])}</b></li>
<li><span class="sw" style="background:var(--s3)"></span> <b>{esc(LONG["temporal"])}</b></li>
<li><span class="sw" style="background:var(--s1)"></span> <b>{esc(LONG["procta"])}</b></li></ul>

<h2>Results</h2>
<div class="tiles">{''.join(tiles)}</div>
<div class="grid2">
<div class="card"><h3>Cheaters caught (of {f["incidents"]})</h3>{bars([(r, O[r]["caught"]) for r in RULES], lambda v: f"{v:.0f}")}</div>
<div class="card"><h3>False alerts per exam (log scale)</h3>{bars([(r, O[r]["false_per_exam"]) for r in RULES], lambda v: f"{v:.1f}", log=True)}</div>
<div class="card"><h3>Alerts per caught cheater</h3>{bars([(r, O[r]["alerts_per_caught_incident"] if O[r]["caught"] else 0) for r in RULES], lambda v: f"{v:.1f}")}</div>
<div class="card"><h3>Honest student gets a phone alert anyway (share of 20 s windows)</h3>{bars([(r, 100 * O[r]["chance_hit_rate"]) for r in RULES], lambda v: f"{v:.0f}", "%")}</div>
</div>
<div class="card"><b>Reading.</b> Frame-level "catches" {f["caught"]} of {f["incidents"]} cheaters, but it raises {f["false_per_exam"]:.0f} false alerts per exam, flags {f["innocents_flagged"]} of {f["innocents"]} innocent students, and gives an honest writing student a phone alert in {100 * f["chance_hit_rate"]:.0f}% of all 20-second windows: many of its catches are luck. PROCTA catches {p["caught"]} of {p["incidents"]} with {p["false_per_exam"]:.1f} false alerts per exam, {p["innocents_flagged"]} innocent students flagged and exactly one alert per caught cheater ({p["alerts_per_caught_incident"]:.1f}). Temporal analysis removes the false alarms ({f["false_per_exam"]:.0f} &rarr; {t["false_per_exam"]:.1f} per exam); context removes the rest ({t["false_per_exam"]:.1f} &rarr; {p["false_per_exam"]:.1f}, innocents {t["innocents_flagged"]} &rarr; {p["innocents_flagged"]}) and catches {p["caught"] - t["caught"]:+d} cheater(s) compared with temporal only.</div>

<h3>Per category</h3>
{table(["category"] + [NAME[r] for r in RULES], cat_rows)}
<h3>Per cheating behaviour (caught / incidents)</h3>
{table(["behaviour"] + [NAME[r] for r in RULES], role_rows)}
<h3>Innocent students wrongly flagged, by what they did</h3>
{table(["innocent behaviour"] + [NAME[r] for r in RULES], inno_rows)}
<h3>Where the false alerts come from</h3>
{table(["cause"] + [NAME[r] for r in RULES], cause_rows)}

<h2>One exam in detail (exam {best["seed"]}, {esc(best["category"])})</h2>
<div class="legend"><span><span class="sw" style="background:var(--cheat);opacity:.5"></span> cheating round</span>
<span><span class="sw" style="background:var(--inno)"></span> innocent lookalike</span>
<span><span class="sw" style="background:var(--s2)"></span> frame-level alert</span><span><span class="sw" style="background:var(--s3)"></span> temporal alert</span>
<span><span class="sw" style="background:var(--s1)"></span> PROCTA alert</span></div>
<div class="card">{tl}</div>
<p class="note">Dots: each rule's alerts on that student (frame-level capped at 60 per row). Hover for times.</p>

<h2>How the experiment works</h2>
<h3>1. The exam</h3>
<p>A 120 s exam in a hall of 30 students (5 rows &times; 6). Every exam has the same cast; the seed decides who plays which role and when. Seats are dealt like cards across the exams of a category, so every seat gets a turn.</p>
{table(["role", "what the student does", "should PROCTA alert?"],
       [[f"cheater: {k.replace('_', ' ')}", esc(ROLE_TXT[k]), "yes, once"] for k in E.CHEATERS] +
       [[f"innocent: {k.replace('_', ' ')}", esc(ROLE_TXT[k]), "no"] for k in E.INNOCENTS] + [["everyone else", "writes", "no"]])}
<p>Every desk holds 1-3 objects (pencil case, ruler, eraser, bottle, calculator). The detector sometimes mistakes them for a phone (calculator 12%, pencil case 6%, eraser 2%, ruler and bottle 1% of the frames) and produces random short false detections, as real detectors do.</p>
{table(["category", "exams", "what makes it hard"], [["easy", "5", "cheaters in rows 1-2, normal light"], ["lookalikes", "5", "every innocent role twice"],
       ["hard", "5", "cheaters in rows 4-5, lights dimmed, invigilator walking through"], ["mixed", "5", "anywhere, dimmed lights, invigilator, a bag blocking an aisle"]])}
<h3>2. The robot (identical for every rule)</h3>
<ol class="steps"><li><b>Overview:</b> stands at the front centre and sweeps the camera over the rows.</li>
<li><b>Suspicion:</b> something is seen for &ge; 1.2 s with confidence &ge; 0.4 &mdash; a behaviour, or <i>hands below the desk</i> (wrists in the lap).</li>
<li><b>Look:</b> a head turn &rarr; turns the camera to that student for 5 s. After a <i>first</i> confirmed head turn it keeps watching that student for up to 25 s (only a walk interrupts).</li>
<li><b>Walk:</b> hands below the desk &rarr; a phone in the lap is hidden by the desk from the front, so it walks to the aisle beside the student (&ge; 1 m away), tilts the camera down and watches.</li>
<li><b>Decide:</b> CONFIRMED when PROCTA raises the alert, REJECTED when nothing is seen for 5 s (or after 8 s); then the next suspicion or back to the front. A blocked aisle is walked around.</li></ol>
<p class="note">Robot over all exams: {rb["distance_m"]:.0f} m walked per exam, {rb["walks"]} walks to a student ({rb["confirmed"]} confirmed, {rb["rejected"]} rejected), {rb["blocked"]} blocked aisles met ({rb["rerouted"]} re-routed).</p>
<h3>3. Scoring</h3>
<ul class="steps"><li>An alert is <b>true</b> if its event type and seat match a cheating round and it fires between the round's start and 1 s after its end; otherwise it is <b>false</b>.</li>
<li>A cheater (all rounds of a repeated behaviour) is <b>caught</b> if at least one round has a true alert.</li>
<li><b>Innocent students flagged</b>: lookalike students with any alert. <b>Chance hit</b>: share of 20 s windows in which an honest student who only writes gets a phone alert.</li>
<li>Settings were fixed on 4 separate tuning exams (seeds 1-4) before these test exams were run once.</li></ul>

<h2>Limitations</h2>
<ul class="steps"><li>Perception is a calibrated noise model, not a trained detector on rendered images (YOLO did not find simulated phones). The simulation tests the decision rules and the robot, not the detector.</li>
<li>Which objects look like a phone, and how often, are assumptions (the pencil case is the confusion seen in the real Test_1 video).</li>
<li>The robot walks kinematically at 0.9 m/s; a single, short phone use far from the robot is often over before it arrives.</li>
<li>{n_ex} exams, {f["incidents"]} cheaters: the 95% intervals above are wide.</li></ul>
</main></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/sim_exp")
    args = ap.parse_args()
    base = ROOT / args.dir
    S = json.loads((base / "summary.json").read_text(encoding="utf-8"))
    out = base / "report.html"
    out.write_text(page(base, S), encoding="utf-8")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
