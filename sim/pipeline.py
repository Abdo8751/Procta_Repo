"""Temporal decision + evidence log, shared by every experimental condition.

  S static   static front camera,  ConfidenceAwareAlerter + EventConsolidator
  A frame    patrolling robot,     FrameLevelAlerter (alert on every detection)
  B temporal patrolling robot,     ConfidenceAwareAlerter + EventConsolidator
  C active   B + active re-observation (the robot controller, sim/active.py)

The policies and the consolidation are the unchanged PROCTA code (procta/temporal.py,
procta/events.py). New alert records go to results/alerts.db (procta/alert_log.py, shown by
scripts/dashboard.py) with sim time, seat, event, confidence, robot pose, evidence image and clip,
and to <out>/alerts.csv for the evaluation.
"""

import csv
import json
from datetime import datetime
from pathlib import Path

from procta.alert_log import AlertLog
from procta.config import Config
from procta.events import EventConsolidator
from procta.temporal import ConfidenceAwareAlerter, FrameLevelAlerter

CONDITIONS = ("S", "A", "B", "C")
NAMES = {"S": "static camera", "A": "frame-level", "B": "temporal", "C": "active re-observation"}


class Pipeline:
    def __init__(self, condition, out_dir, seed, results_dir, evidence=True, clips=True, cfg=None,
                 camera="G1 head camera", resolution="960x540"):
        assert condition in CONDITIONS
        self.cond, self.out, self.results = condition, Path(out_dir), Path(results_dir)
        self.cfg = cfg or Config()
        self.policy = FrameLevelAlerter(self.cfg) if condition == "A" else ConfidenceAwareAlerter(self.cfg)
        self.cons = None if condition == "A" else EventConsolidator(30.0)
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
        self.csv = open(self.out / "alerts.csv", "w", newline="", encoding="utf-8")
        self.w = csv.writer(self.csv)
        self.w.writerow(["track_id", "event_type", "t_alert", "t_start", "confidence", "positive_ratio",
                         "robot_x", "robot_y", "robot_yaw", "point", "state"])
        self.records = []                 # (t, seat, event, conf) of every logged record (HUD list)
        self.current_clip = {}            # key -> clip name
        self.last_note = {}
        self.n_alerts = 0

    def rel(self, p):
        return Path(p).resolve().relative_to(self.results.resolve()).as_posix()

    def episodes(self):
        """Open temporal episodes for the display: [(key, on_time, needed_s, mean_conf, alerted)]."""
        eps = getattr(self.policy, "eps", {})
        out = []
        for key, ep in eps.items():
            conf = ep.conf_sum / ep.n_on if ep.n_on else 0.0
            out.append((key, ep.last_on - ep.start, self.cfg.persistence_for(key[1]), conf, ep.alerted))
        return out

    def step(self, t, perception, annotated=None, robot_pose=(0, 0, 0), point="hall", state=""):
        """One camera frame. Returns the alert records created in this frame."""
        if self.clips is not None and annotated is not None:
            self.clips.push(t, annotated)
        new = []
        for a in self.policy.step(t, perception.signals, perception.present):
            is_new, ev = True, None
            if self.cons is not None:
                ev, is_new = self.cons.on_alert(a, "hall")      # one hall-wide event per seat + type
            if not is_new:
                self.log.update_event(ev.log_id, ev.sightings, ev.t_last_seen)
                continue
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
            self.w.writerow([who, a.event_type, f"{a.t_alert:.2f}", f"{a.t_start:.2f}", a.confidence,
                             a.positive_ratio, f"{x:.3f}", f"{y:.3f}", f"{yaw:.3f}", point, state])
            self.csv.flush()
            self.records.append((t, who, a.event_type, a.confidence))
            new.append(a)
        for key, start, last_on, alerted in getattr(self.policy, "closed", []):
            if alerted and self.cons is not None:
                ev = self.cons.on_episode_end(key, last_on, "hall")
                if ev is not None and ev.log_id:
                    self.log.update_event(ev.log_id, ev.sightings, ev.t_last_seen)
            name = self.current_clip.pop(key, None)
            if name and self.clips is not None:
                self.clips.stop(name, last_on)
        for who, kind, text in perception.notes:                 # context: logged, not alerted
            if t - self.last_note.get((who, kind), -1e9) >= 30:
                self.last_note[(who, kind)] = t
                self.log.observe(t, point, kind, f"{who}: {text}")
        return new

    def observe(self, t, point, kind, note):
        """Robot observation log (arrivals, re-observations, blocked aisles) -> dashboard."""
        self.log.observe(t, point, kind, note)

    def close(self, t, metrics=None):
        if self.clips is not None:
            self.clips.stop_all(t)
            self.clips.join()
        self.csv.close()
        self.log.close()
        if metrics is not None:
            (self.out / "robot_metrics.json").write_text(json.dumps(metrics, indent=1), encoding="utf-8")
