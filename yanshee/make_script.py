"""
Make a printable, randomised behaviour script for the volunteers, so a session is planned, repeatable
and the operator knows exactly when to press the ground-truth keys.

  python make_script.py --students 4 --cheaters 2 --minutes 15 --seed 1
  python make_script.py --students 4 --cheaters 2 --minutes 15 --seed 3 --guide-tests

Each cheater gets phone events (E1) and head-turn events (E3); everybody (cheaters too) gets
look-alikes (calculator in hand, glance at the clock, stretch, drop a pen). Short glances under 1 s are
included on purpose: PROCTA must NOT alert on them.

--guide-tests adds the supervisor's five live tests (placed first, so they always fit), each with a tag:
  occlusion     phone partly covered by the hand for 8 s                 E1_phone    key p
  repeat-short  two phone uses 10 s apart, same seat                      E1_phone    key p (twice)
  repeat-long   two phone uses 60 s apart, same seat                      E1_phone    key p (twice)
  exchange      pass a paper/object to a neighbour                        E2_exchange key e
  unseen        pick a pen up off the floor                               lookalike   key c

Output: script_<seed>.csv and script_<seed>.md (here), and scripts/script_<seed>.html (printable).
"""
import argparse
import csv
import html
import random
from collections import defaultdict
from pathlib import Path

LOOKALIKES = ["hold calculator for 6 s", "look at the clock for 3 s", "stretch arms for 4 s",
              "drop pen and pick it up", "short glance sideways (<1 s)", "read paper with head down 20 s"]
KEYOF = {"E1_phone": "p", "E3_head": "h", "lookalike": "c", "E2_exchange": "e"}
KEY_HELP = "p (phone) / h (head) / c (look-alike) / e (exchange)"

# (tag, event, seat kind, parts [(offset_s, duration_s, instruction), ...])
GUIDE_TESTS = [
    ("occlusion", "E1_phone", "cheater", [
        (0, 8, "take phone out but keep it half covered by your hand, look at it for 8 s, put away")]),
    ("repeat-short", "E1_phone", "cheater", [
        (0, 5, "phone use 1 of 2: look at phone for 5 s, put away (use 2 comes 10 s later)"),
        (15, 5, "phone use 2 of 2: look at phone again for 5 s, put away")]),
    ("repeat-long", "E1_phone", "cheater", [
        (0, 5, "phone use 1 of 2: look at phone for 5 s, put away (use 2 comes 60 s later)"),
        (65, 5, "phone use 2 of 2: look at phone again for 5 s, put away")]),
    ("exchange", "E2_exchange", "cheater", [
        (0, 6, "pass a sheet of paper (or an eraser) to your neighbour")]),
    ("unseen", "lookalike", "honest", [
        (0, 6, "drop your pen on the floor, pick it up, keep writing")]),
]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--students", type=int, default=4)
    p.add_argument("--cheaters", type=int, default=2)
    p.add_argument("--minutes", type=float, default=15)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--phone", type=int, default=3, help="phone events per cheater")
    p.add_argument("--head", type=int, default=3, help="head-turn events per cheater")
    p.add_argument("--looks", type=int, default=4, help="look-alikes per student")
    p.add_argument("--out", default=None,
                   help="folder for csv/md/html (default: csv/md here, html in scripts/ - as before)")
    p.add_argument("--guide-tests", action="store_true",
                   help="add the supervisor's five live tests (occlusion, repeats, exchange, unseen)")
    a = p.parse_args()
    rnd = random.Random(a.seed)
    total = int(a.minutes * 60)
    seats = ["S%d" % (i + 1) for i in range(a.students)]
    cheaters = set(rnd.sample(seats, a.cheaters))
    rows = []   # (start_s, seat, event, instruction, duration_s, tag)
    busy = defaultdict(list)  # per seat: keep a student's own events >= 20 s apart
    taken = []  # all events of all seats: keep them apart so ONE operator can log every event

    def slot(seat, parts):
        """Find a start time where every (offset, duration) part fits the spacing rules; reserve it."""
        span = max(off + dur for off, dur in parts)
        for _ in range(200):
            st = rnd.randint(60, total - span - 30)  # nothing in the first minute (calibration)
            ivs = [(st + off, st + off + dur) for off, dur in parts]
            if all(all(e + 20 < b0 or s > b1 + 20 for b0, b1 in busy[seat]) and
                   all(e + 5 < b0 or s > b1 + 5 for b0, b1 in taken) for s, e in ivs):
                busy[seat].extend(ivs)
                taken.extend(ivs)
                return st
        return None

    if a.guide_tests:
        honest = sorted(set(seats) - cheaters) or seats
        for tag, ev, kind, parts in GUIDE_TESTS:
            seat = rnd.choice(sorted(cheaters) if kind == "cheater" else honest)
            st = slot(seat, [(off, dur) for off, dur, _ in parts])
            if st is None:
                raise SystemExit("Could not fit guide test '%s' into %g minutes; use more --minutes "
                                 "or fewer --phone/--head/--looks." % (tag, a.minutes))
            for off, dur, desc in parts:
                rows.append((st + off, seat, ev, desc, dur, tag))

    for s in seats:
        if s in cheaters:
            for _ in range(a.phone):
                d = rnd.choice([5, 8, 12, 20])
                st = slot(s, [(0, d)])
                if st is not None:
                    rows.append((st, s, "E1_phone", "take phone out, look at it for %d s, put away" % d, d, ""))
            for _ in range(a.head):
                kind = rnd.choice(["long", "repeat"])
                if kind == "long":
                    d = rnd.choice([6, 8])
                    desc = "turn head to neighbour's paper and hold %d s" % d
                else:
                    d = 12
                    desc = "look at neighbour's paper 3 times, ~2 s each, within 12 s"
                st = slot(s, [(0, d)])
                if st is not None:
                    rows.append((st, s, "E3_head", desc, d, ""))
        for _ in range(a.looks):
            desc = rnd.choice(LOOKALIKES)
            d = 20 if "20 s" in desc else 6
            st = slot(s, [(0, d)])
            if st is not None:
                rows.append((st, s, "lookalike", desc, d, ""))
    rows.sort()

    base = Path(a.out) if a.out else Path(".")
    base.mkdir(parents=True, exist_ok=True)
    with open(base / ("script_%d.csv" % a.seed), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_mm_ss", "start_s", "seat", "event", "instruction", "duration_s", "tag"])
        for st, s, ev, desc, d, tag in rows:
            w.writerow(["%02d:%02d" % divmod(st, 60), st, s, ev, desc, d, tag])
    title = "Session script (seed %d): %d students, cheaters: %s, %d min" % (
        a.seed, a.students, ", ".join(sorted(cheaters)), a.minutes)
    md = ["# " + title, "",
          "Everyone: write normally the whole time. Operator: at each line, press the seat number, then "
          + KEY_HELP + " at the start AND again at the end.", "",
          "| time | seat | key | do this | tag |", "|---|---|---|---|---|"]
    for st, s, ev, desc, d, tag in rows:
        md.append("| %02d:%02d | %s | %s %s | %s | %s |" % (st // 60, st % 60, s, s[1:], KEYOF[ev], desc, tag))
    open(base / ("script_%d.md" % a.seed), "w").write("\n".join(md) + "\n")

    out = Path(a.out) if a.out else Path("scripts")
    out.mkdir(exist_ok=True)
    html_path = out / ("script_%d.html" % a.seed)
    html_path.write_text(make_html(a, title, rows), encoding="utf-8")
    print("\n".join(md))
    print("\nSaved %s, %s and %s" % (base / ("script_%d.csv" % a.seed), base / ("script_%d.md" % a.seed), html_path))


def make_html(a, title, rows):
    """One printable page (A4, big font) for the operator, with the key instructions at the top."""
    e = html.escape
    seat_keys = ", ".join("%s = key %s" % (s, s[1:]) for s in ["S%d" % (i + 1) for i in range(a.students)])
    body = []
    for st, s, ev, desc, d, tag in rows:
        body.append('<tr%s><td class="t">%02d:%02d</td><td>%s</td><td class="k">%s&nbsp;%s</td>'
                    '<td>%s</td><td class="g">%s</td></tr>' % (
                        ' class="tagged"' if tag else "", st // 60, st % 60, e(s), e(s[1:]), e(KEYOF[ev]),
                        e(desc), e(tag)))
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Script seed %(seed)d</title>
<style>
  @page { size: A4; margin: 12mm; }
  body { font-family: Arial, Helvetica, sans-serif; font-size: 15pt; color: #000; background: #fff; margin: 0 auto; max-width: 190mm; }
  h1 { font-size: 20pt; margin: 0 0 6pt; }
  .keys { border: 2pt solid #000; padding: 6pt 10pt; margin-bottom: 10pt; font-size: 14pt; }
  .keys p { margin: 3pt 0; }
  kbd { border: 1pt solid #000; border-radius: 3pt; padding: 0 4pt; font-family: inherit; font-weight: bold; }
  table { border-collapse: collapse; width: 100%%; }
  th, td { border: 1pt solid #000; padding: 4pt 6pt; text-align: left; vertical-align: top; }
  th { background: #ddd; }
  thead { display: table-header-group; }
  tr { page-break-inside: avoid; }
  td.t, td.k { white-space: nowrap; font-weight: bold; }
  td.g { white-space: nowrap; }
  tr.tagged td { background: #f0f0f0; }
</style></head><body>
<h1>%(title)s</h1>
<div class="keys">
  <p><b>Operator:</b> click on the video window first. Start your stopwatch when the terminal prints
     <i>recording to ...</i> (that is 00:00 on the screen overlay).</p>
  <p>At each line: press the <b>seat number</b>, then the <b>event key</b>, when it <b>starts</b>, and
     the same two keys again when it <b>ends</b>.</p>
  <p>Seats: %(seat_keys)s.<br>
     Event keys: <kbd>p</kbd> phone &nbsp; <kbd>h</kbd> head turn &nbsp; <kbd>c</kbd> look-alike &nbsp;
     <kbd>e</kbd> exchange &nbsp;&nbsp; (<kbd>q</kbd> quits the session: do not press it by mistake)</p>
  <p><b>Everyone:</b> write normally the whole time. Nothing happens in the first minute (calibration).</p>
</div>
<table>
<thead><tr><th>time</th><th>seat</th><th>keys</th><th>do this</th><th>tag</th></tr></thead>
<tbody>
%(body)s
</tbody></table>
</body></html>
""" % dict(seed=a.seed, title=e(title), seat_keys=e(seat_keys), body="\n".join(body))


if __name__ == "__main__":
    main()
