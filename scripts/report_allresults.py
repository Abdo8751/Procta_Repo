"""Report section 11 (the very end): every result with the same metrics, from results/all_results.json
(python sim/tools/all_results.py)."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLS = ["Rule", "Cheaters caught", "Recall", "Caught within the robot's view", "Precision", "F1", "Accuracy", "Alerts / hour",
        "False alerts / hour"]


def _pov(r):
    if r["rule"].startswith("Reference"):
        return "-"
    if r.get("seen") is None:
        return '<span class="muted">not logged</span>'
    return f'{r["caught_seen"]} / {r["seen"]} ({r["caught_seen"] / r["seen"]:.2f})' if r["seen"] else "-"


def _f(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def _h(x):
    return f"{x:,.0f}" if x >= 10 else f"{x:,.1f}"


def _table(rows):
    head = "".join(f"<th>{c}</th>" for c in COLS)
    body = ""
    for r in rows:
        cls = ' class="pcrow"' if r["rule"].startswith("PROCTA") or r["rule"].startswith("C PROCTA") else \
              ' class="refrow"' if r["rule"].startswith("Reference") else ""
        body += (f'<tr{cls}><td>{r["rule"]}</td><td>{r["caught"]} / {r["cheaters"]}</td><td>{_f(r["recall"])}</td><td>{_pov(r)}</td>'
                 f'<td>{_f(r["precision"])}</td><td>{_f(r["f1"])}</td><td>{_f(r["accuracy"])}</td>'
                 f'<td>{_h(r["alerts_per_hour"])}</td><td>{_h(r["false_per_hour"])}</td></tr>')
    return f'<div class="tw"><table class="num allres"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def section():
    d = json.loads((ROOT / "results/all_results.json").read_text(encoding="utf-8"))
    sims = d["simulation"]
    main, others = sims[:3], sims[3:]
    blocks = ""
    for g in main:
        blocks += f'<h4>{g["title"]}</h4><p class="meta">{g["note"]} &middot; <code>{g["source"]}</code></p>{_table(g["rows"])}'
    older = ""
    for g in others:
        older += f'<h4>{g["title"]}</h4><p class="meta">{g["note"]} &middot; <code>{g["source"]}</code></p>{_table(g["rows"])}'
    hus = d["real"][0]
    m = d["mendeley"]

    def clip(c):
        p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 0.0
        r = c["tp"] / (c["tp"] + c["fn"])
        return p, r, 2 * p * r / (p + r) if p + r else 0.0, (c["tp"] + c["tn"]) / sum(c.values())
    fr, te = clip(m["clips"]["frame"]), clip(m["clips"]["temporal"])
    sig_f1 = 2 * m["frame_precision"] * m["frame_recall"] / (m["frame_precision"] + m["frame_recall"])
    mend = (f'<div class="tw"><table class="num allres n2"><thead><tr><th>Measured on</th><th>Rule</th><th>Recall</th><th>Precision</th>'
            f'<th>F1</th><th>Accuracy</th></tr></thead><tbody>'
            f'<tr><td>15,048 frames</td><td>head-turn signal</td><td>{m["frame_recall"]:.2f}</td><td>{m["frame_precision"]:.2f}</td>'
            f'<td>{sig_f1:.2f}</td><td>{m["frame_accuracy"]:.2f}</td></tr>'
            f'<tr><td>60 clips</td><td>Frame-level</td><td>{fr[1]:.2f}</td><td>{fr[0]:.2f}</td><td>{fr[2]:.2f}</td><td>{fr[3]:.2f}</td></tr>'
            f'<tr class="pcrow"><td>60 clips</td><td>Temporal rule</td><td>{te[1]:.2f}</td><td>{te[0]:.2f}</td><td>{te[2]:.2f}</td><td>{te[3]:.2f}</td></tr>'
            f'</tbody></table></div>')
    t1 = d["test1"]
    t1t = ('<div class="tw"><table class="num allres"><thead><tr><th>Rule</th><th>Alerts</th><th>Alerts / hour</th>'
           '<th>Recall, precision, F1, accuracy</th></tr></thead><tbody>'
           + "".join(f'<tr{" class=pcrow" if k == "PROCTA" else ""}><td>{k}</td><td>{v}</td><td>{v / t1["minutes"] * 60:,.0f}</td>'
                     f'<td>not yet: no ground truth (labelling planned, week 1)</td></tr>' for k, v in t1["alerts"].items())
           + '</tbody></table></div>')
    noise = ('<div class="tw"><table class="num allres n2"><thead><tr><th>Detector misses</th><th>Rule</th><th>Recall</th><th>Precision</th>'
             '<th>F1</th><th>False alerts / hour</th></tr></thead><tbody>'
             + "".join(f'<tr{" class=pcrow" if r["rule"].startswith("PROCTA") else ""}><td>{r["missed"]:.0%}</td><td>{r["rule"]}</td>'
                       f'<td>{r["recall"]:.2f}</td><td>{r["precision"]:.2f}</td>'
                       f'<td>{2 * r["precision"] * r["recall"] / (r["precision"] + r["recall"]):.2f}</td><td>{r["false_per_min"] * 60:.1f}</td></tr>'
                       for r in d["noise"])
             + '</tbody></table></div>')
    v4 = {r["key"]: r for r in sims[0]["rows"]}
    pr, fl = v4["procta"], v4["frame"]
    return f"""
<section id="allresults"><h2>11. All results in one place</h2>
<p>Every run of the project with the same measures, so they can be compared directly. Computed by
<code>sim/tools/all_results.py</code> from the results files (also in <code>results/all_results.md</code>).</p>
<div class="defs">
<div><b>Recall</b> Cheating students caught (at least one correct alert) / all cheating students.</div>
<div><b>Precision</b> Correct alerts / all alerts. An alert is correct when its type and student match a cheating moment.</div>
<div><b>F1</b> 2 &times; precision &times; recall / (precision + recall): one number that needs both.</div>
<div><b>Accuracy</b> Per student: right when a cheater is caught or an honest student is never flagged. Most students are honest,
so a rule that never alerts already scores about 0.82; compare with the grey reference row.</div>
<div><b>Alerts / hour, false alerts / hour</b> Over the total exam time of the run, for the whole hall of 30 students.</div>
<div><b>Caught within the robot's view</b> Of the cheaters the robot actually saw while they cheated (the student detected in its
camera for at least 1 s during cheating), the share caught. Measured from the per-frame camera log, kept since v4; earlier runs did
not log the view ("not logged"). A fixed camera sees every student, so there it equals recall.</div>
</div>

<h3>11.1 The main experiment</h3>
<div class="tiles" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">
<div class="tile"><span class="k">PROCTA precision</span><span class="v">{pr['precision']:.2f}</span><span class="s">frame-level {fl['precision']:.2f}</span></div>
<div class="tile"><span class="k">PROCTA recall</span><span class="v">{pr['recall']:.2f}</span><span class="s">frame-level {fl['recall']:.2f}, mostly by chance</span></div>
<div class="tile"><span class="k">PROCTA: caught within the robot's view</span><span class="v">{pr['caught_seen']} / {pr['seen']}</span><span class="s">{pr['caught_seen'] / pr['seen']:.2f} of the cheaters it saw; it saw {pr['seen']} of {pr['cheaters']}</span></div>
<div class="tile"><span class="k">PROCTA F1</span><span class="v">{pr['f1']:.2f}</span><span class="s">frame-level {fl['f1']:.2f}</span></div>
<div class="tile"><span class="k">PROCTA false alerts / hour</span><span class="v">{pr['false_per_hour']:.0f}</span><span class="s">frame-level {fl['false_per_hour']:,.0f}</span></div>
</div>
{blocks}
<p class="note">Reading the main table: frame-level catches the most cheaters but raises about {fl['false_per_hour']:,.0f} false alerts an hour,
so its precision is {fl['precision']:.2f} and its accuracy is far below the never-alert reference. PROCTA has the best F1 of all rules
({pr['f1']:.2f}) at {pr['false_per_hour']:.0f} false alerts an hour for the whole hall. Temporal only has fewer false alerts but catches 9 fewer
cheaters. Accuracy is close to the reference for every careful rule, because 4 of 5 students are honest: recall, precision and false
alerts per hour say more.</p>
<p class="note"><b>Within the robot's view.</b> The robot saw {pr['seen']} of the {pr['cheaters']} cheaters while they were cheating, so
coverage explains only {pr['cheaters'] - pr['seen']} misses. Of the cheaters it saw, PROCTA caught {pr['caught_seen'] / pr['seen']:.0%}: in
view does not mean the behaviour was visible. The student was seen, but the phone between the knees or the slip under the hand often
was not, or only for a moment. Frame-level's {fl['caught_seen'] / fl['seen']:.0%} comes with {fl['false_per_hour']:,.0f} false alerts an hour.</p>

<h3>11.2 Earlier simulation runs</h3>
{older}
<p class="note">Robot conditions (3 Nov) count recall per cheating event, not per student, so no accuracy. The tuning exams were run
before the head-down setting was chosen.</p>

<h3>11.3 Real video</h3>
<h4>{hus['title']}</h4><p class="meta">{hus['note']} &middot; <code>{hus['source']}</code></p>{_table(hus['rows'])}
<p class="note">On real classroom clips the temporal rule cuts false alerts per hour 11&times; but loses most phones (the phone detector
sees a phone held low at 3 m in too few frames), so its accuracy is slightly lower here.</p>
<h4>Online exam head poses: Mendeley dataset</h4><p class="meta">Head direction only (no phones, no exchanges) &middot; <code>results/eval/mendeley</code></p>{mend}
<h4>Our own recording: Test_1</h4><p class="meta">4 min 31 s, 6 students, phone camera at the front &middot; <code>results/test_1</code></p>{t1t}

<h3>11.4 The rule alone: detector-noise simulation</h3>
<p class="meta">20 &times; 10-minute sessions of synthetic detector output with known truth, per setting &middot; <code>results/simulation</code></p>
{noise}
</section>"""


CSS = """
.defs{display:grid;grid-template-columns:1fr 1fr;gap:8px 18px;border:1px solid var(--line);border-radius:8px;padding:12px 16px;margin:12px 0;font-size:13.5px}
.defs b{display:block;color:var(--accent);font-size:13px}
table.allres td:first-child{white-space:normal}
table.allres tr.pcrow td{background:var(--accent-soft);font-weight:600}
table.allres tr.refrow td{color:var(--muted);font-style:italic}
@media (max-width:640px){.defs{grid-template-columns:1fr}}
"""
