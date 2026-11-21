"""Temporal decision + evidence log, shared by every experimental condition.

  P experiment  the robot (overview strategy + active re-observation) watches the exam ONCE; every camera
                frame goes to three decision rules side by side, each with its own alerts file:
                  frame     FrameLevelAlerter on every detection (baseline: "phone seen -> alert")
                  temporal  ConfidenceAwareAlerter + EventConsolidator on every detection (ablation)
                  procta    temporal + exam context: detections the context explains (calculator, known desk
                            object, clock look, hand-over to the invigilator) are dropped, a phone or a paper
                            pass alerts the first time it is confirmed, a head turn only when it is repeated
                            (2nd confirmed turn within 60 s)
                  ahmad     the published peek rule of Ahmad & Refik (2022), head turns only: every full second of
                            continuous looking is a "peek"; 3 peeks -> an alert, then the count starts again
                            (experiment v3, written to alerts_ahmad.csv)
                Experiment v3: PROCTA also alerts on short repeated peeks: 3 separate looks of >= 1 s within
                30 s (research-based; a single look still never alerts).
                The robot's movement depends only on PROCTA's open episodes and the "hands below the desk"
                cue, so it is identical whichever rule is scored.
  (earlier phases)
  S static   static front camera,  ConfidenceAwareAlerter + EventConsolidator
  A frame    patrolling robot,     FrameLevelAlerter (alert on every detection)
  B temporal patrolling robot,     ConfidenceAwareAlerter + EventConsolidator
  C active   B + active re-observation (the robot controller, sim/active.py)

The policies and the consolidation are the unchanged PROCTA code (procta/temporal.py,
procta/events.py). New alert records of the primary rule (PROCTA in P) go to results/alerts.db
(procta/alert_log.py, shown by scripts/dashboard.py) with sim time, seat, event, confidence, robot pose,
evidence image and clip, and to <out>/alerts.csv; P also writes alerts_<rule>.csv for every rule.
"""

import csv
import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from procta.alert_log import AlertLog
from procta.config import Config
from procta.events import EventConsolidator, RepeatFlagGate
from procta.temporal import Alert, ConfidenceAwareAlerter, FrameLevelAlerter

CONDITIONS = ("S", "A", "B", "C", "P")
NAMES = {"S": "static camera", "A": "frame-level", "B": "temporal", "C": "active re-observation",
         "P": "experiment (frame / temporal / PROCTA on the same run)"}
RULES = ("procta", "temporal", "frame")                 # P: primary first
RULE_NAMES = {"frame": "frame-level", "temporal": "temporal only", "procta": "PROCTA (temporal + context)",
              "ahmad": "Ahmad & Refik peek rule"}
REPEAT_EVENTS = ("head_turned", "looking_down")         # PROCTA: alerted only when repeated (any of these, per
                                                         # student: e.g. head bowed over the lap + a look around)
COLS = ["track_id", "event_type", "t_alert", "t_start", "confidence", "positive_ratio",
        "robot_x", "robot_y", "robot_yaw", "point", "state"]


def _box(d):
    """Detection (centre uv + size on the image) -> (x1, y1, x2, y2) pixels, for the phone dashboard."""
    (u, v), (w, h) = d["uv"], d["size_px"]
    return (u - w / 2, v - h / 2, u + w / 2, v + h / 2)


def experiment_config():
    """Thresholds of the experiment (fixed on the tuning exams 1-4, before the test runs): phone 1.5 s, paper 1 s,
    head turn 3 s; an alert needs a mean confidence x positive ratio >= 0.45 (rejects weak detector glitches)."""
    return Config(event_persistence_s={"material_exchange": 1.0, "phone_in_hand": 1.5, "looking_down": 2.0},
                  min_alert_confidence=0.45)          # looking_down (v4 only): 2 s, NOT yet tuned


class PeekCounter:
    """Short looks at a neighbour, from the per-frame head_turned signal (gaps up to 0.4 s bridged).
    mode "ahmad": every full second of one continuous look = 1 peek; 3 peeks (no time limit) -> alert, reset.
    mode "procta": a look lasting >= 1 s = 1 peek; 3 peeks within window_s -> alert (separate looks only)."""

    def __init__(self, mode, peek_s=1.0, needed=3, window_s=30.0, gap_s=0.4):
        self.mode, self.peek_s, self.needed, self.window_s, self.gap_s = mode, peek_s, needed, window_s, gap_s
        self.look = {}        # seat -> [start, last_on, peeks counted in this look, conf sum, n]
        self.peeks = {}       # seat -> [(t, conf)]

    def step(self, t, signals):
        out = []
        on = {k[0]: c for k, c in signals.items() if k[1] == "head_turned"}
        for seat in list(self.look):
            if seat not in on and t - self.look[seat][1] > self.gap_s:
                del self.look[seat]
        for seat, c in on.items():
            lk = self.look.setdefault(seat, [t, t, 0, 0.0, 0])
            lk[1], lk[3], lk[4] = t, lk[3] + c, lk[4] + 1
            dur = t - lk[0]
            due = int(dur // self.peek_s) if self.mode == "ahmad" else (1 if dur >= self.peek_s else 0)
            while lk[2] < due:
                lk[2] += 1
                ps = self.peeks.setdefault(seat, [])
                ps.append((t, lk[3] / lk[4]))
                if self.mode == "procta":
                    ps[:] = [p for p in ps if t - p[0] <= self.window_s]
                if len(ps) >= self.needed:
                    conf = round(sum(p[1] for p in ps) / len(ps), 3)
                    out.append(Alert(seat, "head_turned", t, ps[0][0], conf, 1.0))
                    ps.clear()
        return out


class Rule:
    """One decision rule on the frame stream: policy (+ consolidation) (+ repeat gate) -> alerts file."""

    def __init__(self, name, cfg, out, context, consolidate, repeat_gate=False, peeks=None):
        self.name, self.context = name, context
        # PROCTA: a look counts from 0.7 s DETECTED (tuned on the v3 tuning exams: the detected head turn is ~0.3 s
        # shorter than the look itself - head movement + smoothing); Ahmad & Refik's rule stays as published (1 s)
        self.peeks = PeekCounter(peeks, peek_s=0.7 if peeks == "procta" else 1.0) if peeks else None
        if peeks == "ahmad":                               # the published rule: peeks only, no other events
            self.policy = None
        else:
            self.policy = ConfidenceAwareAlerter(cfg) if consolidate else FrameLevelAlerter(cfg)
        self.cons = EventConsolidator(30.0) if consolidate else None
        self.gate = RepeatFlagGate(2, cfg.flag_window_s) if repeat_gate else None
        self.csv = open(out, "w", newline="", encoding="utf-8")
        self.w = csv.writer(self.csv)
        self.w.writerow(COLS)
        self.n = 0

    def step(self, t, signals, present):
        """-> [(alert, is_new, event)] for this frame."""
        out = []
        if self.peeks is not None:
            for a in self.peeks.step(t, signals):
                ev, is_new = (self.cons.on_alert(a, "hall") if self.cons is not None else (None, True))
                out.append((a, is_new, ev))
        if self.policy is None:
            return out
        for a in self.policy.step(t, signals, present):
            if self.gate is not None and a.event_type in REPEAT_EVENTS:
                released, _ = self.gate.flag(a, "hall")
                batch = [replace(x, t_alert=t) for x, _ in released]      # released now, not at the 1st turn
            else:
                batch = [a]
            for x in batch:
                ev, is_new = (self.cons.on_alert(x, "hall") if self.cons is not None else (None, True))
                out.append((x, is_new, ev))
        return out

    def write(self, a, robot_pose, point, state):
        x, y, yaw = robot_pose
        self.w.writerow([str(a.track_id), a.event_type, f"{a.t_alert:.2f}", f"{a.t_start:.2f}", a.confidence,
                         a.positive_ratio, f"{x:.3f}", f"{y:.3f}", f"{yaw:.3f}", point, state])
        self.n += 1

    def close(self):
        self.csv.close()


class Pipeline:
    def __init__(self, condition, out_dir, seed, results_dir, evidence=True, clips=True, cfg=None,
                 camera="G1 head camera", resolution="960x540", peeks=False):
        assert condition in CONDITIONS
        self.cond, self.out, self.results = condition, Path(out_dir), Path(results_dir)
        self.cfg = cfg or (experiment_config() if condition == "P" else Config())
        self.out.mkdir(parents=True, exist_ok=True)
        if condition == "P":
            self.rules = [Rule("procta", self.cfg, self.out / "alerts_procta.csv", True, True, True,
                               peeks="procta" if peeks else None),
                          Rule("temporal", self.cfg, self.out / "alerts_temporal.csv", False, True),
                          Rule("frame", self.cfg, self.out / "alerts_frame.csv", False, False)]
            if peeks:                                          # v3: the published baseline on the same frames
                self.rules.append(Rule("ahmad", self.cfg, self.out / "alerts_ahmad.csv", False, False, peeks="ahmad"))
            # robot suspicion only ("hands below the desk"): an episode tracker that never alerts
            self.cue = ConfidenceAwareAlerter(Config(persistence_s=1e9, gap_tolerance_s=self.cfg.gap_tolerance_s))
        else:
            self.rules = [Rule(NAMES[condition], self.cfg, self.out / "alerts.csv", True, condition != "A")]
            self.cue = None
        self.main = self.rules[0]
        self.policy = self.main.policy
        self.evidence = evidence
        (self.out / "evidence").mkdir(parents=True, exist_ok=True)
        self.clips = None
        if clips:
            from procta.clips import ClipRecorder
            self.clips = ClipRecorder(self.out / "evidence")
        started = datetime.now()
        self.session = f"sim_{condition}_s{seed}_{started:%Y%m%d_%H%M%S}"
        self.log = AlertLog(self.results / "alerts.db", self.session, f"sim_{condition}", started, camera, resolution,
                            {"condition": condition, "seed": seed, **self.cfg.to_dict()})
        if condition == "P":                                 # alerts.csv = the primary rule (editor, demo video)
            self.csv = open(self.out / "alerts.csv", "w", newline="", encoding="utf-8")
            self.w = csv.writer(self.csv)
            self.w.writerow(COLS)
        else:
            self.csv, self.w = None, None
        self.records = []                 # (t, seat, event, conf) of every logged record (HUD list)
        self.current_clip = {}            # key -> clip name
        self.last_note = {}
        self.n_alerts = 0
        self.counts = {r.name: 0 for r in self.rules}
        # phone dashboard (python -m procta.dashboard): opt-in, a no-op when no session is running
        from procta.dashboard.hook import DashboardHook
        try:
            import hall_layout as H
            grid = (H.ROWS, H.SEATS)
        except ImportError:
            grid = None
        self.dash = DashboardHook(condition, grid=grid)

    def rel(self, p):
        return Path(p).resolve().relative_to(self.results.resolve()).as_posix()

    def episodes(self):
        """Open temporal episodes for the display and the robot: [(key, on_time, needed_s, mean_conf, alerted)]
        (PROCTA's episodes, plus the "hands below the desk" cue in the experiment)."""
        out = []
        for pol in (self.policy, self.cue):
            for key, ep in getattr(pol, "eps", {}).items():
                conf = ep.conf_sum / ep.n_on if ep.n_on else 0.0
                needed = self.cfg.persistence_s if pol is self.cue else self.cfg.persistence_for(key[1])
                out.append((key, ep.last_on - ep.start, needed, conf, ep.alerted))
        return out

    def watch_seats(self, t, within_s=25.0):
        """PROCTA held a first head turn (no alert yet): [(seat, t_flag)] the robot should keep an eye on."""
        gate = self.main.gate
        if gate is None:
            return []
        return [(str(a.track_id), a.t_alert) for a, _, _ in gate.held if 0 <= t - a.t_alert <= within_s]

    def step(self, t, perception, annotated=None, robot_pose=(0, 0, 0), point="hall", state=""):
        """One camera frame. Returns the alert records of the primary rule created in this frame."""
        if self.clips is not None and annotated is not None:
            self.clips.push(t, annotated)
        if self.dash.on:
            self.dash.frame(t, annotated, {d["seat"]: _box(d) for d in perception.dets if d["label"] == "student"})
        if self.cue is not None:
            self.cue.step(t, perception.cues, perception.present)
        new = []
        for rule in self.rules:
            if self.cond == "P":
                signals = perception.ctx if rule.context else perception.raw
            else:
                signals = perception.signals
            for a, is_new, ev in rule.step(t, signals, perception.present):
                if not is_new:
                    if rule is self.main:
                        self.log.update_event(ev.log_id, ev.sightings, ev.t_last_seen)
                        self.dash.extended(ev.log_id, ev.sightings, ev.t_last_seen)
                    continue
                state_txt = state
                rule.write(a, robot_pose, point, state_txt)
                self.counts[rule.name] += 1
                if rule is not self.main:
                    continue
                if self.w is not None:
                    x, y, yaw = robot_pose
                    self.w.writerow([str(a.track_id), a.event_type, f"{a.t_alert:.2f}", f"{a.t_start:.2f}",
                                     a.confidence, a.positive_ratio, f"{x:.3f}", f"{y:.3f}", f"{yaw:.3f}", point, state])
                new.append(self._log_alert(t, a, ev, annotated, robot_pose, point, state))
        for rule in self.rules:
            rule.csv.flush()
        if self.csv is not None:
            self.csv.flush()
        for key, start, last_on, alerted in getattr(self.policy, "closed", []):
            if alerted and self.main.cons is not None:
                ev = self.main.cons.on_episode_end(key, last_on, "hall")
                if ev is not None and ev.log_id:
                    self.log.update_event(ev.log_id, ev.sightings, ev.t_last_seen)
                    self.dash.extended(ev.log_id, ev.sightings, ev.t_last_seen)
            name = self.current_clip.pop(key, None)
            if name and self.clips is not None:
                self.clips.stop(name, last_on)
        for rule in self.rules[1:]:
            for key, start, last_on, alerted in getattr(rule.policy, "closed", []):
                if alerted and rule.cons is not None:
                    rule.cons.on_episode_end(key, last_on, "hall")
        for who, kind, text in perception.notes:                 # context: logged, not alerted
            if t - self.last_note.get((who, kind), -1e9) >= 30:
                self.last_note[(who, kind)] = t
                self.log.observe(t, point, kind, f"{who}: {text}")
        return new

    def _log_alert(self, t, a, ev, annotated, robot_pose, point, state):
        self.n_alerts += 1
        who = str(a.track_id)
        stem = f"{t:07.1f}s_{who}_{a.event_type}"
        ev_file, clip_file = "", None
        if self.evidence and annotated is not None and (self.cond != "A" or self.n_alerts <= 200):
            import cv2
            p = self.out / "evidence" / f"{stem}.jpg"
            cv2.imwrite(str(p), annotated, [cv2.IMWRITE_JPEG_QUALITY, 85])
            ev_file = self.rel(p)
        if self.clips is not None and self.cond != "A":
            clip_file = self.rel(self.out / "evidence" / self.clips.start(stem, a.t_start))
            self.current_clip[(a.track_id, a.event_type)] = stem
        x, y, yaw = robot_pose
        note = f"robot at ({x:.2f}, {y:.2f}), heading {yaw:+.2f} rad, {point}, {state}"
        row_id = self.log.add(a, ev_file, point, None, clip_file, note)
        if ev is not None:
            ev.log_id = row_id
        self.dash.opened(a, row_id, point=point)
        self.records.append((t, who, a.event_type, a.confidence))
        return a

    def observe(self, t, point, kind, note):
        """Robot observation log (arrivals, re-observations, blocked aisles) -> dashboard."""
        self.log.observe(t, point, kind, note)

    def close(self, t, metrics=None):
        if self.clips is not None:
            self.clips.stop_all(t)
            self.clips.join()
        self.dash.close()
        for rule in self.rules:
            rule.close()
        if self.csv is not None:
            self.csv.close()
        self.log.close()
        if metrics is not None:
            metrics = {**metrics, "alerts_per_rule": self.counts}
            (self.out / "robot_metrics.json").write_text(json.dumps(metrics, indent=1), encoding="utf-8")
