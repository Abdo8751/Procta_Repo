"""Report section 11 (the very end): every result with the same metrics, from results/all_results.json
(python sim/tools/all_results.py)."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ["Rule", "Cheaters caught", "Recall", "Precision", "F1", "Accuracy", "Alerts / hour", "False alerts / hour"]
DETAIL = ["Rule", "Caught once the robot detected it", "Caught within the robot's view", "Median delay",
          "Correct alerts per caught cheater", "Innocent look-alikes flagged", "False alerts per student-hour"]
ROLE_NAMES = {"phone_knees": "Phone between the knees", "phone_quick": "Quick phone checks", "cheat_sheet": "Cheat sheet",
              "peek_neighbour": "Peeks at the neighbour", "paper_pass": "Paper pass"}
LOOK_NAMES = {"nervous_looker": "Looks around a lot", "borrow_pen": "Borrows a pen", "calculator": "Calculator",
              "calculator_lap": "Calculator in the lap", "hands_lap": "Hands in the lap", "single_look": "One look at a neighbour",
              "clock": "Looks at the clock", "glance": "Short glance", "handover": "Hands the sheet to the invigilator"}


def _f(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def _h(x):
    return f"{x:,.0f}" if x >= 10 else f"{x:,.1f}"


def _cls(r):
    return ' class="pcrow"' if r["rule"].startswith(("PROCTA", "C PROCTA")) else \
        ' class="refrow"' if r["rule"].startswith("Reference") else ""


def _wrap(cols, body, extra=""):
    head = "".join(f"<th>{c}</th>" for c in cols)
    return f'<div class="tw"><table class="num allres {extra}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def core(rows):
    return _wrap(CORE, "".join(
        f'<tr{_cls(r)}><td>{r["rule"]}</td><td>{r["caught"]} / {r["cheaters"]}</td><td>{_f(r["recall"])}</td>'
        f'<td>{_f(r["precision"])}</td><td>{_f(r["f1"])}</td><td>{_f(r["accuracy"])}</td>'
        f'<td>{_h(r["alerts_per_hour"])}</td><td>{_h(r["false_per_hour"])}</td></tr>' for r in rows))


def _ratio(a, b):
    return "-" if a is None or not b else f"{a} / {b} ({a / b:.2f})"


def detail(rows, fixed_camera=False):
    body = ""
    for r in rows:
        if r.get("key") == "none":
            continue
        view = _ratio(r.get("caught_seen"), r.get("seen"))
        if r.get("seen") is None:
            view = '<span class="muted">camera view not logged</span>'
        if fixed_camera:
            view = "fixed camera: = recall"
        det = _ratio(r.get("caught_detected"), r.get("detected"))
        delay = "-" if r.get("delay_s") is None else f'{r["delay_s"]:.0f} s'
        inn = "-" if r.get("innocents") is None else f'{r["innocents_flagged"]} / {r["innocents"]}'
        fsh = "-" if r.get("false_per_student_hour") is None else f'{r["false_per_student_hour"]:.2f}'
        body += (f'<tr{_cls(r)}><td>{r["rule"]}</td><td>{det}</td><td>{view}</td><td>{delay}</td>'
                 f'<td>{_f(r.get("alerts_per_caught"))}</td><td>{inn}</td><td>{fsh}</td></tr>')
    return _wrap(DETAIL, body)


def robot(g):
    rb = g.get("robot")
    if not rb:
        return ""
    return (f'<p class="note">Robot in this run: walked {rb["walked_m_per_exam"]:.0f} m per exam; {rb["checks_per_exam"]:.1f} walks to a '
            f'student per exam ({rb["checks_confirmed"]} of {rb["checks"]} confirmed something); {rb["looks_per_exam"]:.1f} '
            f'looks from a viewpoint per exam.</p>')


def group(g, fixed_camera=False):
    return (f'<h4>{g["title"]}</h4><p class="meta">{g["note"]} &middot; <code>{g["source"]}</code></p>'
            + core(g["rows"]) + (detail(g["rows"], fixed_camera) if any("detected" in r for r in g["rows"]) else "")
            + robot(g))


def per_behaviour(groups):
    """Cheaters caught per behaviour and look-alikes flagged per behaviour, for v4 (and v5) side by side."""
    keys = [("frame", "Frame-level"), ("temporal", "Temporal only"), ("procta", "PROCTA")]
    roles = ["phone_knees", "phone_quick", "cheat_sheet", "peek_neighbour", "paper_pass"]
    cols = ["Cheating behaviour"] + [f"{n} ({gname})" for gname, _ in groups for _, n in keys]
    body = ""
    for role in roles:
        cells = []
        for _, g in groups:
            rows = {r["key"]: r for r in g["rows"]}
            for k, _ in keys:
                pr = rows[k].get("per_role", {}).get(role, {"caught": 0, "of": 0})
                cells.append(f'{pr["caught"]} / {pr["of"]}')
        body += f'<tr><td>{ROLE_NAMES[role]}</td>' + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    t1 = _wrap(cols, body)
    looks = sorted({k for _, g in groups for r in g["rows"] for k in (r.get("innocent_roles_flagged") or {})} | set(LOOK_NAMES))
    cols2 = ["Honest look-alike behaviour"] + [f"{n} ({gname})" for gname, _ in groups for _, n in keys]
    body2 = ""
    for lk in looks:
        cells = []
        for _, g in groups:
            rows = {r["key"]: r for r in g["rows"]}
            for k, _ in keys:
                n = (rows[k].get("innocent_roles_total") or {}).get(lk)
                f = (rows[k].get("innocent_roles_flagged") or {}).get(lk, 0)
                cells.append(f"{f} / {n}" if n else "-")
        body2 += f'<tr><td>{LOOK_NAMES.get(lk, lk)}</td>' + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    t2 = _wrap(cols2, body2)
    return t1, t2


def section():
    d = json.loads((ROOT / "results/all_results.json").read_text(encoding="utf-8"))
    sims = d["simulation"]
    v5 = d.get("v5")
    main, others = sims[:3], sims[3:]
    blocks = "".join(group(g) for g in main)
    older = "".join(group(g) for g in others)
    hus = d["real"][0]
    m = d["mendeley"]

    def clip(c):
        p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 0.0
        r = c["tp"] / (c["tp"] + c["fn"])
        return p, r, 2 * p * r / (p + r) if p + r else 0.0, (c["tp"] + c["tn"]) / sum(c.values())
    fr, te = clip(m["clips"]["frame"]), clip(m["clips"]["temporal"])
    sig_f1 = 2 * m["frame_precision"] * m["frame_recall"] / (m["frame_precision"] + m["frame_recall"])
    mend = _wrap(["Measured on", "Rule", "Recall", "Precision", "F1", "Accuracy"],
                 f'<tr><td>15,048 frames</td><td>head-turn signal</td><td>{m["frame_recall"]:.2f}</td><td>{m["frame_precision"]:.2f}</td>'
                 f'<td>{sig_f1:.2f}</td><td>{m["frame_accuracy"]:.2f}</td></tr>'
                 f'<tr><td>60 clips</td><td>Frame-level</td><td>{fr[1]:.2f}</td><td>{fr[0]:.2f}</td><td>{fr[2]:.2f}</td><td>{fr[3]:.2f}</td></tr>'
                 f'<tr class="pcrow"><td>60 clips</td><td>Temporal rule</td><td>{te[1]:.2f}</td><td>{te[0]:.2f}</td><td>{te[2]:.2f}</td><td>{te[3]:.2f}</td></tr>', "n2")
    t1 = d["test1"]
    t1t = _wrap(["Rule", "Alerts", "Alerts / hour", "Recall, precision, F1, accuracy"],
                "".join(f'<tr{" class=pcrow" if k == "PROCTA" else ""}><td>{k}</td><td>{v}</td><td>{v / t1["minutes"] * 60:,.0f}</td>'
                        f'<td>not yet: no ground truth (labelling planned, week 1)</td></tr>' for k, v in t1["alerts"].items()))
    noise = _wrap(["Detector misses", "Rule", "Recall", "Precision", "F1", "False alerts / hour"],
                  "".join(f'<tr{" class=pcrow" if r["rule"].startswith("PROCTA") else ""}><td>{r["missed"]:.0%}</td><td>{r["rule"]}</td>'
                          f'<td>{r["recall"]:.2f}</td><td>{r["precision"]:.2f}</td>'
                          f'<td>{2 * r["precision"] * r["recall"] / (r["precision"] + r["recall"]):.2f}</td><td>{r["false_per_min"] * 60:.1f}</td></tr>'
                          for r in d["noise"]), "n2")
    v4 = {r["key"]: r for r in sims[0]["rows"]}
    pr, fl = v4["procta"], v4["frame"]
    beh_groups = [("v4", sims[0])] + ([("v5", v5)] if v5 else [])
    beh1, beh2 = per_behaviour(beh_groups)

    v5_html = ""
    if v5:
        q = {r["key"]: r for r in v5["rows"]}
        p5, f5 = q["procta"], q["frame"]
        v5_html = f"""
<h3>11.2 A much busier exam: experiment v5</h3>
<p>The same hall, robot and settings as v4 (nothing re-tuned), with far more happening: 8 cheaters instead of 5, every other student an
honest look-alike (21 per exam, most of them doing it more than once), and an everyday movement from every student about every 10 s
instead of 15 s. It tests whether PROCTA's low false-alert rate survives a much busier room.</p>
<div class="tiles" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">
<div class="tile"><span class="k">PROCTA false alerts / hour</span><span class="v">{p5['false_per_hour']:.0f}</span><span class="s">v4: {pr['false_per_hour']:.0f}; frame-level {f5['false_per_hour']:,.0f}</span></div>
<div class="tile"><span class="k">PROCTA recall</span><span class="v">{p5['recall']:.2f}</span><span class="s">{p5['caught']} of {p5['cheaters']}; v4: {pr['recall']:.2f}</span></div>
<div class="tile"><span class="k">PROCTA precision</span><span class="v">{p5['precision']:.2f}</span><span class="s">v4: {pr['precision']:.2f}</span></div>
<div class="tile"><span class="k">PROCTA F1</span><span class="v">{p5['f1']:.2f}</span><span class="s">v4: {pr['f1']:.2f}</span></div>
<div class="tile"><span class="k">Innocent look-alikes flagged</span><span class="v">{p5['innocents_flagged']} / {p5['innocents']}</span><span class="s">frame-level {f5['innocents_flagged']} / {f5['innocents']}</span></div>
</div>
{group(v5)}
<p class="note"><b>What v5 shows.</b> In a much busier room PROCTA's false alerts did not rise: {p5['false_per_hour']:.0f} an hour
(v4: {pr['false_per_hour']:.0f}), precision {p5['precision']:.2f}, and {p5['innocents_flagged']} of {p5['innocents']} honest look-alikes flagged,
the fewest of any rule. Recall fell to {p5['recall']:.2f}: with 8 cheaters at once the one robot checks fewer of them closely. The robot's
detector reported {p5['detected']} of {p5['cheaters']} cheaters, and PROCTA confirmed {p5['caught_detected']} of those
({p5['caught_detected'] / p5['detected']:.0%}, v4: {pr['caught_detected'] / pr['detected']:.0%}). The settings were not re-tuned for v5.</p>"""

    n0 = 3 if v5 else 2
    fun = d.get("funnel", {})
    WHY = {"too_short": "too short to confirm", "context": "explained away by the exam context", "weak": "too weak / unsteady",
           "not_repeated": "a head turn not repeated", "alert": "alerted, but as another behaviour or too late", "unknown": "other"}
    fcols = ["Where each cheater ended up (PROCTA)"] + [f"{k} ({fun[k]['total']} cheaters)" for k in fun]
    def frow(label, key, strong=False):
        cells = "".join(f"<td>{fun[k][key]} ({fun[k][key] / fun[k]['total']:.0%})</td>" for k in fun)
        return f'<tr{" class=pcrow" if strong else ""}><td>{label}</td>{cells}</tr>'
    whys = sorted({w for k in fun for w in fun[k]["why"]}, key=lambda w: list(WHY).index(w) if w in WHY else 9)
    fbody = (frow("<b>Caught</b>", "caught", True)
             + frow("Missed: the robot detected the cheating, PROCTA did not confirm it", "detected_not_confirmed")
             + "".join(f'<tr><td>&nbsp;&nbsp;&nbsp;of which: {WHY.get(w, w)}</td>'
                       + "".join(f"<td>{fun[k]['why'].get(w, 0)}</td>" for k in fun) + "</tr>" for w in whys)
             + frow("Missed: in the robot's view, but the cheating was never detected", "in_view_not_detected")
             + frow("Missed: never in the robot's view while cheating", "not_in_view")
             + f'<tr class="refrow"><td>Seen by the robot / detected by the robot</td>'
             + "".join(f"<td>{fun[k]['seen']} / {fun[k]['detected']}</td>" for k in fun) + "</tr>")
    ftable = _wrap(fcols, fbody)
    rcols = ["Behaviour"] + [f"{k}: caught / detected, not confirmed / not detected / not in view" for k in fun]
    rbody = ""
    for role in ["phone_knees", "phone_quick", "cheat_sheet", "peek_neighbour", "paper_pass"]:
        cells = ""
        for k in fun:
            r = fun[k]["roles"].get(role)
            cells += "<td>-</td>" if not r else (f"<td>{r['caught']} / {r['detected_not_confirmed']} / {r['in_view_not_detected']} / "
                                                  f"{r['not_in_view']} <span class=muted>(of {r['total']})</span></td>")
        rbody += f"<tr><td>{ROLE_NAMES[role]}</td>{cells}</tr>"
    rtable = _wrap(rcols, rbody)
    funnel_html = "" if not fun else f"""
<h3>Where every cheater ended up</h3>
<p>Each cheater falls in exactly one row: caught, or missed for one of three reasons. "Detected" means the robot's detector reported
the cheating at least once; "in view" means the robot's camera saw the student for at least 1 s while cheating.</p>
{ftable}
<p class="note">Most misses are not about where the robot looked: PROCTA had detections of the cheater but they were too short to confirm
(a phone between the knees seen for a moment, a 1-3 s look at a slip), or the exam context explained them as allowed (a phone in the lap
taken for a calculator). Paper passes are the exception: most were never detected or never in view.</p>
{rtable}"""
    return f"""
<section id="allresults"><h2>11. All results in one place</h2>
<p>Every run of the project with the same measures, so they can be compared directly. Each simulation run has two tables: the main
measures, then the detail measures. Computed by <code>sim/tools/all_results.py</code> from the results files (also in
<code>results/all_results.md</code>).</p>
<div class="defs">
<div><b>Recall</b> Cheating students caught (at least one correct alert) / all cheating students.</div>
<div><b>Precision</b> Correct alerts / all alerts. An alert is correct when its type and student match a cheating moment.</div>
<div><b>F1</b> 2 &times; precision &times; recall / (precision + recall): one number that needs both.</div>
<div><b>Accuracy</b> Per student: right when a cheater is caught or an honest student is never flagged. Most students are honest,
so a rule that never alerts already scores about 0.8; compare with the grey reference row.</div>
<div><b>Alerts / hour, false alerts / hour</b> Over the total exam time of the run, for the whole hall.</div>
<div><b>Caught once the robot detected it</b> Of the cheaters whose cheating the robot's detector reported at least once while they
cheated, the share caught. Separates "the robot never noticed it" from "the rule did not confirm it". Every run.</div>
<div><b>Caught within the robot's view</b> Of the cheaters the robot's camera saw for at least 1 s while they cheated, the share
caught. Logged per frame since v4.</div>
<div><b>Median delay</b> Time from the start of cheating to the first correct alert.</div>
<div><b>Correct alerts per caught cheater</b> 1 = one reviewable alert per cheating student; more = duplicates for the invigilator.</div>
<div><b>False alerts per student-hour</b> The review load one student causes in an hour; multiply by the class size.</div>
</div>

<h3>11.1 The main experiment (v4)</h3>
<div class="tiles" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">
<div class="tile"><span class="k">PROCTA precision</span><span class="v">{pr['precision']:.2f}</span><span class="s">frame-level {fl['precision']:.2f}</span></div>
<div class="tile"><span class="k">PROCTA recall</span><span class="v">{pr['recall']:.2f}</span><span class="s">frame-level {fl['recall']:.2f}, mostly by chance</span></div>
<div class="tile"><span class="k">PROCTA: caught once detected</span><span class="v">{pr['caught_detected']} / {pr['detected']}</span><span class="s">the robot detected {pr['detected']} of {pr['cheaters']} cheaters</span></div>
<div class="tile"><span class="k">PROCTA F1</span><span class="v">{pr['f1']:.2f}</span><span class="s">frame-level {fl['f1']:.2f}</span></div>
<div class="tile"><span class="k">PROCTA false alerts / hour</span><span class="v">{pr['false_per_hour']:.0f}</span><span class="s">frame-level {fl['false_per_hour']:,.0f}</span></div>
</div>
{blocks}
<p class="note">Reading the main table: frame-level catches the most cheaters but raises about {fl['false_per_hour']:,.0f} false alerts an hour,
so its precision is {fl['precision']:.2f} and its accuracy is far below the never-alert reference. PROCTA has the best F1 of all rules
({pr['f1']:.2f}) at {pr['false_per_hour']:.0f} false alerts an hour for the whole hall. Accuracy is close to the reference for every careful
rule, because 4 of 5 students are honest: recall, precision and false alerts per hour say more.</p>
<p class="note"><b>Where the misses come from.</b> The robot's camera saw {pr['seen']} of the {pr['cheaters']} cheaters while they cheated,
and its detector reported the cheating of {pr['detected']}. So {pr['cheaters'] - pr['detected']} misses were never detected at all, and of
the {pr['detected']} that were, PROCTA confirmed {pr['caught_detected']} ({pr['caught_detected'] / pr['detected']:.0%}): the rest were
detected too briefly or too unsteadily to confirm (a phone between the knees seen for a moment, a 1-3 s look at a slip).</p>
{v5_html}
{funnel_html}
<h3>11.{n0} Per behaviour</h3>
<p>Cheaters caught per cheating behaviour, and honest look-alike students flagged per behaviour (lower is better).</p>
{beh1}
{beh2}

<h3>11.{n0 + 1} Earlier simulation runs</h3>
{older}
<p class="note">Robot conditions (3 Nov) count recall per cheating event, not per student, so no accuracy. The tuning exams were run
before the head-down setting was chosen. Runs before v4 did not record the camera view, so "caught within view" is not available
there; "caught once detected" is.</p>

<h3>11.{n0 + 2} Real video</h3>
<h4>{hus['title']}</h4><p class="meta">{hus['note']} &middot; <code>{hus['source']}</code></p>{core(hus['rows'])}
<p class="note">On real classroom clips the temporal rule cuts false alerts per hour 11&times; but loses most phones (the phone detector
sees a phone held low at 3 m in too few frames), so its accuracy is slightly lower here. A fixed camera sees every student, so "within
view" equals recall.</p>
<h4>Online exam head poses: Mendeley dataset</h4><p class="meta">Head direction only (no phones, no exchanges) &middot; <code>results/eval/mendeley</code></p>{mend}
<h4>Our own recording: Test_1</h4><p class="meta">4 min 31 s, 6 students, phone camera at the front &middot; <code>results/test_1</code></p>{t1t}

<h3>11.{n0 + 3} The rule alone: detector-noise simulation</h3>
<p class="meta">20 &times; 10-minute sessions of synthetic detector output with known truth, per setting &middot; <code>results/simulation</code></p>
{noise}
</section>"""


CSS = """
.defs{display:grid;grid-template-columns:1fr 1fr;gap:8px 18px;border:1px solid var(--line);border-radius:8px;padding:12px 16px;margin:12px 0;font-size:13.5px}
.defs b{display:block;color:var(--accent);font-size:13px}
table.allres td:first-child{white-space:normal}
table.allres tr.pcrow td{background:var(--accent-soft);font-weight:600}
table.allres tr.refrow td{color:var(--muted);font-style:italic}
.muted{color:var(--muted)}
@media (max-width:640px){.defs{grid-template-columns:1fr}}
"""
