"""Scenario editor + live runner for the Webots exam hall (point and click).

  python sim/editor.py [scenario.json]    (or double-click sim_editor.bat in the repo root)

1. Click a student in the hall plan, pick what they do (phone, calculator, look left / right,
   pass paper, look at the clock, ...), start and duration, "Add".
2. Optional: invigilator walk, dimmed lights, blocked aisle; exam length; number of students (fewer than 30
   leaves desks empty: grey in the hall plan, see hall_layout.occupied_seats).
3. "Run live" saves the scenario (sim/scenarios/<name>.json), checks it, closes the Webots window
   this editor started before, and opens Webots in real time with the robot (condition P by default: the
   experiment, PROCTA and frame-level scored on the same robot run).
4. The right panel shows the score while it runs: every event CAUGHT / MISSED / ignored, false alerts.
5. Change something, "Run live" again. "Stop" closes the simulation.

Results go to results/sim_runs/<name>_<condition>/ and to the dashboard (scripts/dashboard.py).
"""

import json
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

SIM = Path(__file__).resolve().parent
ROOT = SIM.parent
sys.path.insert(0, str(SIM))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SIM / "tools"))

import hall_layout as H  # noqa: E402
import run as R  # noqa: E402
import scenario_files as F  # noqa: E402

DASH_PORT = 8765
PHONE_PORT = 8000         # phone dashboard (python -m procta.dashboard): a new session + QR for every run

# label in the menu -> (scenario kind, extra field)
ACTIONS = {
    "phone hidden in the lap  (cheating)": ("phone", {}),
    "phone held up, visible  (cheating)": ("phone_visible", {}),
    "look left  (cheating)": ("head_turn", {"towards": "left"}),
    "look right  (cheating)": ("head_turn", {"towards": "right"}),
    "pass paper to the left  (cheating)": ("pass_paper", {"to": "left"}),
    "pass paper to the right  (cheating)": ("pass_paper", {"to": "right"}),
    "calculator  (allowed)": ("calculator", {}),
    "hands in the lap, no phone  (allowed)": ("hands_lap", {}),
    "calculator under the desk  (allowed)": ("calculator_lap", {}),
    "look at the clock  (allowed)": ("look_clock", {}),
    "one look left  (allowed once; repeated = cheating)": ("single_look", {"towards": "left"}),
    "one look right  (allowed once; repeated = cheating)": ("single_look", {"towards": "right"}),
    "short glance left  (allowed, < 2 s)": ("glance", {"towards": "left"}),
    "short glance right  (allowed, < 2 s)": ("glance", {"towards": "right"}),
    "hand sheet to invigilator  (allowed)": ("hand_to_invigilator", {}),
    "raise hand  (no ground truth)": ("raise_hand", {}),
    "stretch  (normal)": ("fidget_stretch", {}),
    "fix clothes  (normal)": ("fidget_fix_clothes", {}),
    "touch / rub face  (normal)": ("fidget_touch_face", {}),
    "scratch head  (normal)": ("fidget_scratch_head", {}),
    "head resting on hand  (normal)": ("fidget_head_on_hand", {}),
    "shift posture  (normal)": ("fidget_posture_shift", {}),
    "arrange papers  (normal)": ("fidget_arrange_papers", {}),
    "REALISTIC: phone between the knees, nervous  (cheating)": ("phone_sneaky", {}),
    "REALISTIC: cheat sheet under the hand  (cheating)": ("cheat_sheet", {}),
    "REALISTIC: peeks at left neighbour  (cheating)": ("peek_neighbour", {"towards": "left"}),
    "REALISTIC: peeks at right neighbour  (cheating)": ("peek_neighbour", {"towards": "right"}),
    "REALISTIC: looks around a lot  (allowed, restless)": ("nervous_looker", {}),
    "REALISTIC: borrows a pen from the left  (allowed)": ("borrow_pen", {"to": "left"}),
    "REALISTIC: borrows a pen from the right  (allowed)": ("borrow_pen", {"to": "right"}),
    "EVERYDAY: readjusts the chair  (normal)": ("fidget_adjust_chair", {}),
    "EVERYDAY: looks up, thinking (pen at the chin)  (normal)": ("fidget_think_up", {}),
    "EVERYDAY: leans in to read the question  (normal)": ("fidget_read_close", {}),
    "EVERYDAY: rubs the eyes  (normal)": ("fidget_rub_eyes", {}),
    "EVERYDAY: drinks water  (normal)": ("fidget_drink", {}),
    "EVERYDAY: turns the page  (normal)": ("fidget_turn_page", {}),
    "EVERYDAY: leans back  (normal)": ("fidget_lean_back", {}),
    "EVERYDAY: pauses, pen on the paper  (normal)": ("fidget_pen_pause", {}),
}
SHORT = {"phone": "PHONE", "phone_visible": "PHONE", "hands_lap": "LAP", "single_look": "look1", "head_turn": "LOOK", "pass_paper": "PASS", "calculator": "CALC", "calculator_lap": "CALC-LAP", "look_clock": "CLOCK",
         "glance": "glance", "hand_to_invigilator": "HAND-IN", "raise_hand": "HAND",
         **{f"fidget_{k}": k.split("_")[0] for k in ("stretch", "fix_clothes", "touch_face", "scratch_head", "head_on_hand", "posture_shift", "arrange_papers")}}
SHORT.update({f"fidget_{k}": k.split("_")[0] for k in ("adjust_chair", "think_up", "read_close", "rub_eyes",
                                                       "drink", "turn_page", "lean_back", "pen_pause")})
SHORT.update({"phone_sneaky": "PHONE~", "cheat_sheet": "SHEET", "peek_neighbour": "PEEK", "nervous_looker": "restless",
              "borrow_pen": "pen"})
CHEAT = {"phone", "phone_visible", "head_turn", "pass_paper", "phone_sneaky", "cheat_sheet", "peek_neighbour"}
CONDITIONS = {"P - experiment: one robot run, PROCTA vs frame-level": "P",
              "C - robot looks / walks to check (earlier version)": "C", "B - temporal rule, robot stays at the front": "B",
              "A - frame-level baseline (alert every frame)": "A", "S - static wall camera": "S"}


def label_of(e):
    for k, (kind, extra) in ACTIONS.items():
        if kind == e["kind"] and all(e.get(f) == v for f, v in extra.items()):
            return k.split("  (")[0]
    return e["kind"]


class Editor(tk.Tk):
    def __init__(self, start_file=None):
        super().__init__()
        self.title("PROCTA - exam scenario editor")
        self.geometry("1560x830")
        self.proc = None
        self.phone_page_open = False
        self.out_dir = None
        self.selected = None
        self.events = []
        self.seat_btn = {}
        self._build()
        start = Path(start_file) if start_file else None
        if start and not start.is_absolute() and not start.exists():
            start = SIM / "scenarios" / start.name
        self.load(start if start and start.exists() else SIM / "scenarios/demo_exam.json"
                  if (SIM / "scenarios/demo_exam.json").exists() else SIM / "scenarios/example.json")
        self.after(2000, self._tick)

    # ------------------------------------------------------------ layout
    def _build(self):
        top = ttk.Frame(self, padding=6)
        top.pack(fill="x")
        ttk.Label(top, text="Scenario:").pack(side="left")
        self.files = ttk.Combobox(top, width=28, values=self._scenario_files())
        self.files.pack(side="left", padx=4)
        self.files.bind("<<ComboboxSelected>>", lambda e: self.load(SIM / "scenarios" / self.files.get()))
        ttk.Button(top, text="New (empty)", command=self.new).pack(side="left", padx=2)
        ttk.Label(top, text="  save as:").pack(side="left")
        self.name = tk.StringVar(value="my_exam")
        ttk.Entry(top, textvariable=self.name, width=16).pack(side="left")
        ttk.Label(top, text=".json   exam length (s):").pack(side="left")
        self.duration = tk.StringVar(value="180")
        ttk.Entry(top, textvariable=self.duration, width=6).pack(side="left")
        ttk.Label(top, text="   students:").pack(side="left")
        self.students = tk.StringVar(value=str(len(H.all_seat_ids())))
        sb = ttk.Spinbox(top, from_=2, to=len(H.all_seat_ids()), textvariable=self.students, width=4,
                         command=self.refresh)
        sb.pack(side="left")
        sb.bind("<KeyRelease>", lambda e: self.refresh())

        body = ttk.Frame(self, padding=6)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="y")
        mid = ttk.Frame(body, padding=(10, 0))
        mid.pack(side="left", fill="both", expand=True)
        right = ttk.Frame(body)
        right.pack(side="left", fill="both")

        # hall plan (top = front of the hall; students face the front, so S1 / their left is on the left)
        ttk.Label(left, text="FRONT  (board, invigilator desk, robot start point P0)", foreground="#555").pack()
        grid = ttk.Frame(left, padding=4)
        grid.pack()
        for r in range(1, H.ROWS + 1):
            ttk.Label(grid, text=f"row {r}").grid(row=r, column=0, padx=4)
            for s in range(1, H.SEATS + 1):
                seat = f"R{r}S{s}"
                b = tk.Button(grid, text=seat, width=9, height=3, relief="raised", bg="#eeeeee",
                              command=lambda x=seat: self.select(x))
                b.grid(row=r, column=s, padx=3, pady=3)
                self.seat_btn[seat] = b
        ttk.Label(left, text="BACK  (aisles 0..4 = gaps between seat columns, from the left)", foreground="#555").pack()
        ttk.Label(left, text="red = cheating event, blue = allowed behaviour, yellow = selected", foreground="#555").pack(pady=4)

        # add an event
        form = ttk.LabelFrame(left, text="What does the selected student do?", padding=8)
        form.pack(fill="x", pady=6)
        self.sel_lbl = ttk.Label(form, text="click a student above", font=("Segoe UI", 11, "bold"))
        self.sel_lbl.grid(row=0, column=0, columnspan=4, sticky="w")
        self.action = ttk.Combobox(form, values=list(ACTIONS), width=38, state="readonly")
        self.action.current(0)
        self.action.grid(row=1, column=0, columnspan=4, sticky="w", pady=4)
        ttk.Label(form, text="start (s)").grid(row=2, column=0, sticky="w")
        self.start = tk.StringVar(value="10")
        ttk.Entry(form, textvariable=self.start, width=6).grid(row=2, column=1, sticky="w")
        ttk.Label(form, text="duration (s)").grid(row=2, column=2, sticky="w")
        self.dur = tk.StringVar(value="15")
        ttk.Entry(form, textvariable=self.dur, width=6).grid(row=2, column=3, sticky="w")
        ttk.Button(form, text="Add", command=self.add).grid(row=3, column=0, pady=6, sticky="w")
        ttk.Label(form, text="tip: cheating needs >= 3 s to be confirmed; far rows need longer",
                  foreground="#777").grid(row=3, column=1, columnspan=3, sticky="w")

        # event list
        ttk.Label(mid, text="Events in this exam", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.tree = ttk.Treeview(mid, columns=("seat", "what", "start", "dur"), show="headings", height=14)
        for c, w in (("seat", 70), ("what", 220), ("start", 70), ("dur", 80)):
            self.tree.heading(c, text={"seat": "student", "what": "does", "start": "start s", "dur": "duration s"}[c])
            self.tree.column(c, width=w)
        self.tree.pack(fill="x")
        bb = ttk.Frame(mid)
        bb.pack(fill="x", pady=4)
        ttk.Button(bb, text="Delete selected", command=self.delete).pack(side="left")
        ttk.Button(bb, text="Clear all", command=self.clear).pack(side="left", padx=4)

        ex = ttk.LabelFrame(mid, text="Situations", padding=8)
        ex.pack(fill="x", pady=6)
        self.inv_on, self.inv_t, self.inv_aisle = tk.BooleanVar(), tk.StringVar(value="60"), tk.StringVar(value="2")
        ttk.Checkbutton(ex, text="invigilator walks down aisle", variable=self.inv_on).grid(row=0, column=0, sticky="w")
        ttk.Entry(ex, textvariable=self.inv_aisle, width=4).grid(row=0, column=1)
        ttk.Label(ex, text="at (s)").grid(row=0, column=2)
        ttk.Entry(ex, textvariable=self.inv_t, width=6).grid(row=0, column=3)
        self.dim_on, self.dim_t, self.dim_d = tk.BooleanVar(), tk.StringVar(value="90"), tk.StringVar(value="30")
        ttk.Checkbutton(ex, text="lights dimmed (35 %) from (s)", variable=self.dim_on).grid(row=1, column=0, sticky="w")
        ttk.Entry(ex, textvariable=self.dim_t, width=4).grid(row=1, column=1)
        ttk.Label(ex, text="for (s)").grid(row=1, column=2)
        ttk.Entry(ex, textvariable=self.dim_d, width=6).grid(row=1, column=3)
        self.real_on = tk.BooleanVar(value=True)
        ttk.Checkbutton(ex, text="realistic students (v4: human movement, head-down cue)",
                        variable=self.real_on).grid(row=4, column=0, columnspan=4, sticky="w")
        self.fidget_on = tk.BooleanVar(value=True)
        ttk.Checkbutton(ex, text="everyday movements for every student (stretching, touching the face, ...)",
                        variable=self.fidget_on).grid(row=3, column=0, columnspan=4, sticky="w")
        self.blk_on, self.blk_aisle, self.blk_row = tk.BooleanVar(), tk.StringVar(value="1"), tk.StringVar(value="2")
        ttk.Checkbutton(ex, text="bag blocks aisle", variable=self.blk_on).grid(row=2, column=0, sticky="w")
        ttk.Entry(ex, textvariable=self.blk_aisle, width=4).grid(row=2, column=1)
        ttk.Label(ex, text="after row").grid(row=2, column=2)
        ttk.Entry(ex, textvariable=self.blk_row, width=6).grid(row=2, column=3)

        runf = ttk.LabelFrame(mid, text="Run", padding=8)
        runf.pack(fill="x", pady=6)
        self.cond = ttk.Combobox(runf, values=list(CONDITIONS), width=44, state="readonly")
        self.cond.current(0)
        self.cond.grid(row=0, column=0, columnspan=3, sticky="w")
        self.strategy = ttk.Combobox(runf, values=["multiview (several viewpoints, walk only to check)",
                                                   "overview (front first, then walk)", "patrol (walk the loop)"],
                                     width=30, state="readonly")
        self.strategy.current(0)
        self.strategy.grid(row=1, column=0, columnspan=3, sticky="w", pady=4)
        s = ttk.Style(self)
        s.configure("Run.TButton", font=("Segoe UI", 11, "bold"))
        ttk.Button(runf, text="Run live in Webots", style="Run.TButton", command=self.run_live).grid(row=2, column=0, pady=4)
        ttk.Button(runf, text="Stop simulation", command=self.stop).grid(row=2, column=1, padx=6)
        ttk.Button(runf, text="Check only", command=self.check).grid(row=2, column=2)
        self.status = ttk.Label(mid, text="", foreground="#a00", wraplength=520, justify="left")
        self.status.pack(anchor="w", fill="x")

        ttk.Label(right, text="Live result", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.result = tk.Text(right, width=84, height=40, font=("Consolas", 9), wrap="word")
        self.result.pack(fill="both", expand=True)
        for tag, col in (("ok", "#1a7f1a"), ("bad", "#c00000"), ("false", "#d06000"), ("ign", "#1f5fbf"),
                         ("dim", "#888888"), ("head", "#000000")):
            self.result.tag_configure(tag, foreground=col)
        self.result.tag_configure("head", font=("Consolas", 10, "bold"))

    # ------------------------------------------------------------ scenario <-> widgets
    def _scenario_files(self):
        return sorted(p.name for p in (SIM / "scenarios").glob("*.json"))

    def load(self, path):
        try:
            d = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            messagebox.showerror("load", str(e))
            return
        self.files.set(Path(path).name)
        stem = Path(path).stem                  # reference scenarios are saved as <name>_edit, never over my_exam
        self.name.set(stem if stem not in ("showcase", "showcase_exp", "demo_exam", "example", "demo", "demo_v3", "demo_v4")
                      else f"{stem}_edit")
        self.duration.set(str(int(d.get("duration", 180))))
        self.students.set(str(d.get("students", len(H.all_seat_ids()))))
        self.fidget_on.set(bool(d.get("everyday_movements", False)))
        self.real_on.set(bool(d.get("realistic_students", False)))
        self.events = [dict(e) for e in d.get("events", [])]
        w = (d.get("invigilator_walks") or [None])[0]
        self.inv_on.set(bool(w))
        if w:
            self.inv_t.set(str(w["start"]))
            self.inv_aisle.set(str(w.get("aisle", 2)))
        L = (d.get("dim_lights") or [None])[0]
        self.dim_on.set(bool(L))
        if L:
            self.dim_t.set(str(L["start"]))
            self.dim_d.set(str(L.get("duration", 30)))
        b = (d.get("blocked_aisles") or [None])[0]
        self.blk_on.set(bool(b))
        if b:
            self.blk_aisle.set(str(b.get("aisle", 1)))
            self.blk_row.set(str(b.get("between_rows", [2, 3])[0]))
        self.refresh()

    def n_students(self):
        try:
            return max(2, min(len(H.all_seat_ids()), int(self.students.get())))
        except ValueError:
            return len(H.all_seat_ids())

    def new(self):
        self.events = []
        self.inv_on.set(False)
        self.dim_on.set(False)
        self.blk_on.set(False)
        self.name.set("my_exam")
        self.refresh()

    def to_json(self):
        d = {"name": self.name.get().strip() or "my_exam", "duration": float(self.duration.get()),
             "events": sorted(self.events, key=lambda e: e["start"]),
             "invigilator_walks": [], "dim_lights": [], "blocked_aisles": []}
        if self.n_students() < len(H.all_seat_ids()):
            d["students"] = self.n_students()
        if self.fidget_on.get():
            d["everyday_movements"] = True
        if self.real_on.get():
            d["realistic_students"] = True
        if self.inv_on.get():
            d["invigilator_walks"].append({"start": float(self.inv_t.get()), "aisle": int(self.inv_aisle.get())})
        if self.dim_on.get():
            d["dim_lights"].append({"start": float(self.dim_t.get()), "duration": float(self.dim_d.get()), "level": 0.35})
        if self.blk_on.get():
            r = int(self.blk_row.get())
            d["blocked_aisles"].append({"start": 0, "aisle": int(self.blk_aisle.get()), "between_rows": [r, r + 1]})
        return d

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for i, e in enumerate(sorted(self.events, key=lambda e: e["start"])):
            self.tree.insert("", "end", iid=str(id(e)), values=(e["seat"], label_of(e), e["start"], e.get("duration", "")))
        present = set(H.occupied_seats(self.n_students()))
        for seat, b in self.seat_btn.items():
            if seat not in present:
                bad = any(e["seat"] == seat for e in self.events)
                b.configure(text=f"{seat}\n(empty desk)", bg="#f4a3a3" if bad else "#cfcfcf", state="disabled")
                continue
            b.configure(state="normal")
            evs = sorted((e for e in self.events if e["seat"] == seat), key=lambda e: e["start"])
            txt = seat + "".join(f"\n{SHORT[e['kind']]} {e['start']:g}s" for e in evs[:2])
            col = "#ffd84d" if seat == self.selected else "#f4a3a3" if any(e["kind"] in CHEAT for e in evs) \
                else "#a9c8f4" if evs else "#eeeeee"
            b.configure(text=txt, bg=col)

    def select(self, seat):
        if seat not in H.occupied_seats(self.n_students()):
            return
        self.selected = seat
        self.sel_lbl.configure(text=f"student {seat}  (row {seat[1]}, seat {seat[3:]})")
        self.refresh()

    def add(self):
        if not self.selected:
            self.status.configure(text="Click a student in the hall plan first.")
            return
        try:
            start, dur = float(self.start.get()), float(self.dur.get())
        except ValueError:
            self.status.configure(text="start and duration must be numbers")
            return
        kind, extra = ACTIONS[self.action.get()]
        if kind == "glance":
            dur = min(dur, 1.5)
        new = {"kind": kind, "seat": self.selected, "start": start, "duration": dur, **extra}
        gone = self.overlapping(new, self.events)
        self.events = [e for e in self.events if not any(e is g for g in gone)] + [new]
        self.start.set(f"{start + dur + 5:g}")
        self.status.configure(text=("Replaced: " + ", ".join(f"{g['seat']} {label_of(g)} at {g['start']:g} s" for g in gone))
                              if gone else "", foreground="#070")
        self.refresh()

    @staticmethod
    def event_seats(e):
        """The students an event occupies: the student, plus the neighbour for a paper pass / borrowed pen."""
        seats = {e["seat"]}
        if e["kind"] in ("pass_paper", "borrow_pen"):
            other = H.neighbour(e["seat"], e.get("to", "right"))
            if other:
                seats.add(other)
        return seats

    def overlapping(self, new, events):
        """Events that share a student with `new` and overlap it in time (they are replaced by `new`)."""
        a, b = float(new["start"]), float(new["start"]) + float(new.get("duration", 5.0))
        seats = self.event_seats(new)
        return [e for e in events if e is not new and self.event_seats(e) & seats
                and float(e["start"]) < b and a < float(e["start"]) + float(e.get("duration", 5.0))]

    def tidy(self):
        """Fix what would stop the run, instead of refusing it: events on empty desks are dropped, and where two
        events of one student overlap, the one added later wins. -> list of what was removed."""
        present, kept, removed = set(H.occupied_seats(self.n_students())), [], []
        for e in self.events:
            if not self.event_seats(e) <= present:
                removed.append(f"{e['seat']} {label_of(e)} (empty desk)")
                continue
            for g in self.overlapping(e, kept):
                kept = [k for k in kept if k is not g]
                removed.append(f"{g['seat']} {label_of(g)} at {g['start']:g} s (overlapped a later event)")
            kept.append(e)
        self.events = kept
        return removed

    def delete(self):
        ids = set(self.tree.selection())
        self.events = [e for e in self.events if str(id(e)) not in ids]
        self.refresh()

    def clear(self):
        self.events = []
        self.refresh()

    def save(self):
        """Write the scenario and validate it. Returns the path or None."""
        name = "".join(c for c in (self.name.get().strip() or "my_exam") if c.isalnum() or c in "_-")
        if name in ("showcase", "showcase_exp", "demo_exam", "example", "demo", "demo_v3", "demo_v4"):
            name += "_edit"                                # keep the reference scenarios unchanged
            self.name.set(name)
        fixed = self.tidy()
        if fixed:
            self.refresh()
        try:
            d = self.to_json()
        except ValueError:
            self.status.configure(text="exam length / situation fields must be numbers")
            return None
        p = SIM / "scenarios" / f"{name}.json"
        p.write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
        try:
            F.load(p)
        except ValueError as e:
            self.status.configure(text=f"Saved {p.name}, but fix these first:\n{e}")
            messagebox.showwarning("PROCTA - fix the scenario first",
                                   f"The simulation was not started. Fix these in the event list:\n\n{e}\n\n"
                                   "Tip: two events on the same student must not overlap in time "
                                   "(new events last 15 s unless you change the duration).")
            return None
        self.files.configure(values=self._scenario_files())
        self.files.set(p.name)
        self.status.configure(text=f"OK - saved sim/scenarios/{p.name}" +
                              (f". Removed to make it run: {'; '.join(fixed)}" if fixed else ""), foreground="#070")
        self.after(4000, lambda: self.status.configure(foreground="#a00"))
        return p

    def check(self):
        self.save()

    # ------------------------------------------------------------ Webots
    def stop(self):
        if self.proc and self.proc.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], capture_output=True)
        self.proc = None

    def run_live(self):
        p = self.save()
        if p is None:
            return
        self.stop()
        try:   # always regenerate (0.3 s): undoes a world accidentally saved in Webots mid-run
            subprocess.run([sys.executable, str(SIM / "tools/build_world.py")], check=True, capture_output=True)
        except subprocess.CalledProcessError as e:
            self.status.configure(text=f"world rebuild failed: {e}")
            return
        cond = CONDITIONS[self.cond.get()]
        strategy = self.strategy.get().split(" ")[0]
        rel = f"results/sim_runs/{p.stem}_{cond}"
        self.out_dir = ROOT / rel
        for f in ("alerts.csv", "alerts_frame.csv", "alerts_temporal.csv", "alerts_procta.csv", "decisions.tsv",
                  "robot_done.flag", "scenario_done.flag"):
            (self.out_dir / f).unlink(missing_ok=True)
        cfg = {"mode": "scenario", "scenario": str(p), "condition": cond, "strategy": strategy, "out": rel, "v3": True,
               "v4": self.real_on.get(),
               "quit_when_done": False, "display": True, "evidence": True, "clips": False,
               "snapshots_s": 1e6}                       # 1e6: no snapshots, but log which seats are in view
        (SIM / "run_config.json").write_text(json.dumps(cfg), encoding="utf-8")
        env = dict(**__import__("os").environ)
        env["PATH"] = str(ROOT / ".venv" / "Scripts") + ";" + env["PATH"]
        dash = self.ensure_dashboard()
        phone = self.new_phone_session(f"{p.stem} · {cond} · {__import__('time').strftime('%H:%M')}")
        self.proc = subprocess.Popen([str(R.WEBOTS), "--mode=realtime", str(R.WORLD)], env=env)
        self.status.configure(text=f"Webots starting: {p.name}, condition {cond}, {strategy}. "
                                   f"Watch the 'G1: hud' and 'G1: map' windows. {dash}. {phone}", foreground="#070")

    def new_phone_session(self, name):
        """Every run gets its own phone-dashboard session: a new link and a new QR code (the QR page
        http://localhost:8000/host switches to it by itself; the previous session's link stops working).
        Starts the phone server (python -m procta.dashboard) if it is not running yet."""
        import time
        import urllib.error
        import urllib.request
        import webbrowser
        req = urllib.request.Request(f"http://127.0.0.1:{PHONE_PORT}/host/new", method="POST",
                                     data=json.dumps({"name": name}).encode(),
                                     headers={"Content-Type": "application/json", "X-PROCTA": "1"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(req, timeout=2) as r:
                d = json.loads(r.read())
            started = False
        except urllib.error.HTTPError:                    # something else (an older dashboard) holds the port
            return f"Phone: port {PHONE_PORT} is busy with an older dashboard - close it, then Run again"
        except Exception:
            flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            subprocess.Popen([sys.executable, "-m", "procta.dashboard", "--session", name, "--port", str(PHONE_PORT)],
                             cwd=str(ROOT), creationflags=flags)
            started, d = True, None
            for _ in range(30):                           # up before Webots starts sending alerts
                time.sleep(0.15)
                try:
                    with opener.open(f"http://127.0.0.1:{PHONE_PORT}/host/token", timeout=0.5) as r:
                        d = json.loads(r.read())
                    break
                except Exception:
                    pass
        if started or not self.phone_page_open:
            self.phone_page_open = True
            self.after(800, lambda: webbrowser.open(f"http://localhost:{PHONE_PORT}/host"))
        if d and d.get("url"):
            self.after(300, lambda: self.show_qr(d["url"], d.get("name") or name))
        if not d:
            return "Phone: dashboard did not start (see its window)"
        return "Phone: new session - scan the QR code in the pop-up window"

    def show_qr(self, url, name):
        """Pop-up window with this run's QR code, on top of everything (replaces the previous run's pop-up)."""
        import tkinter as tk
        try:
            import qrcode
            from PIL import ImageTk
        except ImportError as e:                          # no QR library: the link alone
            qrcode = None
            print(f"[editor] no QR image ({e})")
        old = getattr(self, "qr_win", None)
        if old is not None and old.winfo_exists():
            old.destroy()
        w = self.qr_win = tk.Toplevel(self)
        w.title("PROCTA - scan to follow this run on your phone")
        w.configure(bg="white", padx=24, pady=18)
        tk.Label(w, text="New session: scan with your phone", font=("Segoe UI", 16, "bold"), bg="white").pack()
        tk.Label(w, text=name, font=("Segoe UI", 12), fg="#555", bg="white").pack(pady=(2, 10))
        if qrcode is not None:
            img = qrcode.make(url, box_size=9, border=2).get_image().convert("RGB")
            self.qr_img = ImageTk.PhotoImage(img)          # keep a reference, or Tk shows nothing
            tk.Label(w, image=self.qr_img, bg="white").pack()
        link = tk.Entry(w, font=("Consolas", 11), width=len(url) + 2, justify="center", relief="flat",
                        readonlybackground="white")
        link.insert(0, url)
        link.configure(state="readonly")
        link.pack(pady=(10, 4))
        tk.Label(w, text="Phone on the same Wi-Fi as this laptop. The previous run's link no longer works.",
                 font=("Segoe UI", 10), fg="#666", bg="white").pack()
        tk.Button(w, text="Close", command=w.destroy, font=("Segoe UI", 11), padx=16).pack(pady=(12, 0))
        w.attributes("-topmost", True)                     # in front of the editor and the Webots window
        w.lift()
        w.focus_force()

    def ensure_dashboard(self):
        """The alert dashboard (scripts/dashboard.py, 127.0.0.1 only): started and opened in the browser
        if it is not running yet; every PROCTA alert of the run then raises its alarm there."""
        import socket
        import webbrowser
        with socket.socket() as s:
            s.settimeout(0.3)
            if s.connect_ex(("127.0.0.1", DASH_PORT)) == 0:
                return f"Alerts: dashboard http://localhost:{DASH_PORT}"
        flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        subprocess.Popen([sys.executable, str(ROOT / "scripts/dashboard.py"), "--port", str(DASH_PORT)],
                         cwd=str(ROOT), creationflags=flags)
        self.after(1500, lambda: webbrowser.open(f"http://localhost:{DASH_PORT}"))
        return f"Dashboard started: http://localhost:{DASH_PORT}"

    # ------------------------------------------------------------ live result
    def _tick(self):
        try:
            self.show_result()
        except Exception as e:                            # files half-written while Webots runs
            self.result.insert("end", f"\n({e})", "dim")
        self.after(2000, self._tick)

    def show_result(self):
        d = self.out_dir
        if d is None or not (d / "alerts.csv").exists() or not list(d.glob("gt_*.csv")):
            return
        import compose_demo as C
        gt, extra = C.load_run(d)
        tr = C.trace(d) if (d / "trace.tsv").exists() else []
        t_now = tr[-1]["t"] if tr else 0.0
        if tr:
            C.explain(gt, C.read_frames(d / "view.tsv"), C.read_frames(d / "signals.tsv", signals=True), tr,
                      C.dim_periods(C.scenario_json(d)))
        R_ = self.result
        R_.delete("1.0", "end")
        running = self.proc is not None and self.proc.poll() is None
        R_.insert("end", f"{d.name}   sim time {t_now:.0f} s{'  (running)' if running else ''}\n", "head")
        if (d / "alerts_frame.csv").exists():                 # experiment: the baseline saw the same frames
            n = {r: max(0, len((d / f"alerts_{r}.csv").read_text(encoding="utf-8").splitlines()) - 1)
                 for r in ("procta", "temporal", "frame")}
            R_.insert("end", f"same frames: PROCTA {n['procta']} alerts | temporal only {n['temporal']} | "
                             f"frame-level {n['frame']}\n", "dim")
        R_.insert("end", "\n")
        tg = [g for g in gt if g["target"]]
        caught = sum(1 for g in tg if g["alert"])
        false = sum(1 for g in gt if not g["target"] and g["alert"]) + len(extra)
        R_.insert("end", f"caught {caught} / {len(tg)}     false alerts {false}\n\n", "head")
        for g in gt:
            seat = C.short_seat(g["seat"])
            what = C.WHAT[g["event_type"]]
            line = f"{g['start']:4.0f}s {seat:9s} {what:20s} "
            if t_now < g["start"]:
                R_.insert("end", line + "upcoming\n", "dim")
            elif g["target"] and g["alert"]:
                a = g["alert"]
                R_.insert("end", line + f"CAUGHT at {a['t']:.0f} s ({a['how']})\n", "ok")
            elif g["target"] and t_now <= g["end"] + C.GRACE_S:
                R_.insert("end", line + "happening ...\n", "dim")
            elif g["target"]:
                R_.insert("end", line + f"MISSED - {g.get('why', '')}\n", "bad")
            elif g["alert"]:
                R_.insert("end", line + f"FALSE ALERT - {C.FALSE_WHY[g['event_type']]}\n", "false")
            elif t_now > g["end"] + C.GRACE_S:
                R_.insert("end", line + "correctly ignored\n", "ign")
            else:
                R_.insert("end", line + "happening (allowed)\n", "dim")
        for a in extra:
            R_.insert("end", f"{a['t']:5.0f}s  {a['seat']:10s} {C.WHAT.get(a['type'], a['type']):18s} "
                             f"FALSE ALERT - nothing happened there\n", "false")
        if (d / "decisions.tsv").exists():
            R_.insert("end", "\nrobot decisions\n", "head")
            for line in (d / "decisions.tsv").read_text(encoding="utf-8").splitlines()[-12:]:
                t, _, s = line.partition("\t")
                R_.insert("end", f"{float(t):6.1f}s {s}\n", "ok" if "CONFIRMED" in s else "dim")

    def destroy(self):
        if self.proc and self.proc.poll() is None and messagebox.askyesno("PROCTA", "Close the Webots simulation too?"):
            self.stop()
        super().destroy()


if __name__ == "__main__":
    Editor(sys.argv[1] if len(sys.argv) > 1 else None).mainloop()
