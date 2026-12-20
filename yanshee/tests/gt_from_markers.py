# Test helper: build gt.csv from the marker pixel the fake camera draws (phone=blue, head=green)
import csv, sys, cv2
d = sys.argv[1]
frames = list(csv.DictReader(open(d + "/frames.csv")))
cap = cv2.VideoCapture(d + "/video.mp4")
state = {"E1_phone": None, "E3_head": None}; rows = []; t = 0
for fr in frames:
    ok, img = cap.read()
    if not ok: break
    t = float(fr["t"]); b, g, _ = [int(x) for x in img[2, 2]]
    for ev, on in (("E1_phone", b > 128), ("E3_head", g > 128)):
        if on and state[ev] is None: state[ev] = t
        if not on and state[ev] is not None: rows.append(("S1", ev, state[ev], t)); state[ev] = None
for ev, st in state.items():
    if st is not None: rows.append(("S1", ev, st, t))
# head: the 3 short turns within 10 s are ONE behaviour; the lone 0.4 s glance is a look-alike
merged = []
for r in sorted(rows, key=lambda r: r[2]):
    if r[1] == "E3_head" and r[3] - r[2] < 0.8:
        merged.append(("S1", "lookalike", r[2], r[3])); continue
    if merged and r[1] == "E3_head" and merged[-1][1] == "E3_head" and r[2] - merged[-1][3] < 4:
        merged[-1] = ("S1", "E3_head", merged[-1][2], r[3]); continue
    merged.append(r)
w = csv.writer(open(d + "/gt.csv", "w", newline="")); w.writerow(["seat", "event", "start_t", "end_t"])
for r in merged: w.writerow([r[0], r[1], "%.3f" % r[2], "%.3f" % r[3]])
print(len(merged), "gt rows")
