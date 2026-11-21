"""Patrol behaviour of the G1 for the conditions A / B / C (sim/pipeline.py), on RobotInterface.

States (shown in the in-sim display):
  PATROL       walking the aisles to the next permitted observation point (walking towards the
               front, the torso turns sideways so the camera sees faces in the neighbouring columns)
  OBSERVE      dwelling at a point (~6 s, torso sweeps left and right)
  RE-OBSERVE   condition C: walking to / watching the best point for an uncertain seat
  CONFIRMED / REJECTED   outcome of a re-observation (shown for 1.5 s)
  BLOCKED      an obstacle in the aisle ahead: the edge is marked blocked, the route re-planned
               (or the point skipped when it cannot be reached)
  WAIT         the invigilator is right in front of the robot
Perception runs on every camera frame, also while walking.
"""

import math
from collections import Counter, defaultdict
from pathlib import Path

import hall_layout as H
import navigation as N
from active import ActiveObserver, candidates_from
from hud import draw_hud, draw_map, to_display
from perception import SimSensor, seen_from_webots
from pipeline import Pipeline

import settings

_R = settings.load("robot")
DWELL_S = _R["patrol_dwell_s"]
WALK_LOOK = _R["walk_look_rad"]                 # torso yaw (rad) used to look sideways while walking to the front
PAUSE_S = _R["pause_s"]                   # condition C: stop and look at an unconfirmed candidate while walking (v2:
                                # any candidate seen >= 1 s, not only far / low-confidence ones)
PAUSE_EVERY_S = _R["pause_every_s"]
SWEEP = _R["patrol_sweep_rad"]                    # torso sweep (rad) while dwelling
LAP_PITCH = 0.5                 # camera pitch (rad) while checking a lap from beside the desk
SHOW_S = 1.5                    # how long CONFIRMED / REJECTED / BLOCKED stay on the display
# strategy "multiview" (experiment v3): watch from several points, each facing the students, and move to the one
# that sees the students not seen for longest; walk to a student only to settle an uncertainty (sim/active.py)
VIEWPOINTS = ("P0", "P3", "P4", "R1", "R3")
VIEW_DWELL_S = 12.0             # minimum time at a viewpoint before moving on
VIEW_MAX_M = 9.0                # seats farther than this count as unseen from a viewpoint
VIEW_STALE_CAP_S = 40.0         # staleness counted up to this (a long-unseen seat does not dominate forever)
VIEW_MAX_DWELL_S = 25.0         # after this long at one viewpoint, change the angle (the best OTHER viewpoint)


class Brain:
    def __init__(self, g1, cond, out, seed, results_dir, hud=None, minimap=None, perception="sim_sensor",
                 evidence=True, clips=True, snapshots_s=0.0, start_point=None, strategy=None, v3=False, v4=False, phone=True):
        self.g1, self.cond = g1, cond
        self.cam = g1.cam
        self.period = self.cam.getSamplingPeriod() / 1000
        self.cam.recognitionEnable(self.cam.getSamplingPeriod())
        self.graph = N.AisleGraph()
        # experiment (P): phones are hidden in laps, so a phone or "hands below the desk" is checked from beside
        # multiview (v3): a "phone" seen above the desk (often a hand at the face) gets a look; only hands below the
        # desk need the walk to the student's side (tuned on the v3 tuning exams 1-4)
        beside = ("hands_below_desk",) if (strategy or _R["strategy"]) == "multiview" else ("hands_below_desk", "phone_in_hand")
        self.active = (ActiveObserver(self.graph, beside=beside) if cond == "P"
                       else ActiveObserver(self.graph) if cond == "C" else None)
        if perception == "yolo":
            from perception import YoloPerception
            from procta.config import Config
            from procta.context import ExamContext
            import simcfg
            ctx = ExamContext.load(simcfg.SIM / "configs/exam_context_sim.json")
            ycfg = Config(imgsz=960, det_imgsz=960, async_objects=False, det_frame_skip=2,
                          pose_model=str(simcfg.ROOT / "models/yolov8n-pose.pt"),
                          det_model=str(simcfg.ROOT / "models/yolov8n.pt"))
            self.yolo = YoloPerception(ycfg, "context", ctx, ctx.observation_points[0])
            self.sensor = None
        else:
            self.yolo = None
            from perception import default_noise
            noise = default_noise()
            noise.look_down_cue = noise.look_down_cue or v4      # v4: the "head down" cue
            self.sensor = SimSensor(noise, mode="context", seed=seed, dt=self.period)
        self.pipe = Pipeline(cond, out, seed, results_dir, evidence=evidence, clips=clips, peeks=v3, signal_log=v4,
                             phone=phone, v4=v4)
        self.hud, self.minimap = hud, minimap
        self.out, self.snapshots_s, self.last_snap = Path(out), snapshots_s, -1e9
        # navigation / state
        self.state, self.detail = "PATROL", ""
        # start the loop at the patrol point nearest to the start position (no long first walk)
        g0 = N.AisleGraph()
        self.order_i = min(range(len(H.PATROL_ORDER)),
                           key=lambda i: g0.length(g0.shortest_path("START", H.PATROL_ORDER[i])))
        if start_point in H.PATROL_ORDER:            # scripted demo: start standing at a patrol point
            px, py, pyaw = H.OBSERVATION_POINTS[start_point]
            g1.teleport(px, py, pyaw)
            self.order_i = H.PATROL_ORDER.index(start_point)
        self.goal = H.PATROL_ORDER[self.order_i]
        self.strategy = strategy or _R["strategy"]
        start_point = start_point or _R["start_point"]
        self.views = [v for v in VIEWPOINTS if v in H.PERMITTED_POINTS] if self.strategy == "multiview" else ["P0"]
        self.view_since, self.view_moves, self.last_view = 0.0, [], {}
        if self.strategy in ("overview", "multiview"):  # watch the whole hall from the front first
            self.goal = "P0"
            if start_point == "P0":
                g1.teleport(*H.OVERVIEW_POINT)
        self.sweep_t0 = 0.0
        self.look_until = -1.0
        self.looks = 0
        self.decisions = []
        self.pause_kind = "point"        # dwell at a patrol point, or a pause while walking (C)
        self.last_pause = -1e9
        self.waypoints, self.final_yaw, self.prev_node, self.next_node = [], 0.0, "START", None
        self.path_nodes = []
        self.until = 0.0
        self.extended = 0.0
        self.torso_goal = 0.0
        self.reobs = None               # dict(seat, key, point, reason, t_start, t_arrived)
        self.last_frame_t = -1.0
        self.blocked_xy = []
        self.wait_since = None
        # metrics
        self.row_seat_s = defaultdict(float)
        self.state_s = Counter()
        self.reobservations, self.blocks, self.extends = [], [], 0
        self.loops = 0
        self.pauses = 0
        self.trace = open(Path(out) / "trace.tsv", "w", encoding="utf-8")
        self.trace.write("t\tstate\tdetail\tx\ty\tyaw\ttorso\tgoal\tn_seen\tmodels\tsignals\n")
        self.last_trace = -1.0
        self.sigfile = open(Path(out) / "signals.tsv", "w", encoding="utf-8")   # every frame's signals
        self.decfile = open(Path(out) / "decisions.tsv", "w", encoding="utf-8")  # every decision (look / walk / outcome)
        # seats in view per frame (demo / debug runs only): explains what the robot could not see
        self.viewfile = open(Path(out) / "view.tsv", "w", encoding="utf-8") if snapshots_s else None
        self._plan(self.goal)

    # ------------------------------------------------------------ helpers
    def t(self):
        return self.g1.time()

    def pose(self):
        return self.g1.pose()

    def _plan(self, goal, start=None):
        start = start or self.graph.nearest(*self.pose()[:2])
        path = self.graph.shortest_path(start, goal)
        if path is None:
            return False
        self.path_nodes = path
        self.waypoints = [self.graph.pos[n] for n in path[1:]] or [self.graph.pos[goal]]
        self.final_yaw = H.PERMITTED_POINTS[goal][2] if goal in H.PERMITTED_POINTS else math.pi
        self.prev_node, self.next_node = path[0], (path[1] if len(path) > 1 else goal)
        self.goal = goal
        self._next_waypoint()
        return True

    def _next_waypoint(self):
        if not self.waypoints:
            return
        x, y = self.waypoints[0]
        px, py, _ = self.pose()
        last = len(self.waypoints) == 1
        heading = math.atan2(y - py, x - px)
        self.g1.move_to(x, y, self.final_yaw if last else heading)

    def _advance(self):
        """Walking: next waypoint when the current one is reached. -> True when the route is done."""
        if self.g1.is_moving():
            return False
        if self.waypoints:
            self.waypoints.pop(0)
            i = len(self.path_nodes) - len(self.waypoints) - 1
            if 0 <= i < len(self.path_nodes):
                self.prev_node = self.path_nodes[i]
                self.next_node = self.path_nodes[i + 1] if i + 1 < len(self.path_nodes) else None
        if self.waypoints:
            self._next_waypoint()
            return False
        return True

    def _set(self, state, detail="", hold=None):
        self.state, self.detail = state, detail
        if hold is not None:
            self.until = self.t() + hold

    def _next_patrol(self):
        if self.strategy in ("overview", "multiview"):  # next candidate, else back to an overview point
            if self.active:
                self.active.new_loop()                 # walk budget per investigation
                t = self.t()
                act = self.active.decide(candidates_from(self.pipe.episodes(), t), self.pose(), t, None, 6.0, True)
                if act[0] == "goto":
                    _, seat, point, reason, key = act
                    self._start_reobs(t, seat, point, reason, key, "after an investigation")
                    return
            goal = self._best_view(self.t()) if self.strategy == "multiview" else "P0"
            if self._plan(goal):
                self._set("PATROL", f"-> {goal} (overview)")
            else:
                self._set("BLOCKED", "overview point not reachable", hold=5.0)
            return
        for _ in range(len(H.PATROL_ORDER)):
            self.order_i = (self.order_i + 1) % len(H.PATROL_ORDER)
            if self.order_i == 0:
                self.loops += 1
                if self.active:
                    self.active.new_loop()
            goal = H.PATROL_ORDER[self.order_i]
            if self._plan(goal):
                self._set("PATROL", f"-> {goal}")
                return
            self.pipe.observe(self.t(), goal, "skipped_point", f"{goal} not reachable (blocked aisle)")
        self._set("BLOCKED", "no reachable point", hold=5.0)

    # ------------------------------------------------------------ perception
    def _perceive(self, t):
        pos, ori = self.g1.camera_pose()
        seen = seen_from_webots(self.cam.getRecognitionObjects(), pos, ori)
        frame = self.g1.camera_frame()
        if self.yolo is not None:
            perc = self.yolo(frame, pos, ori, self.cam.getFov(), t)
        else:
            perc = self.sensor(seen, pos, t)
        for seat in perc.present:
            self.row_seat_s[H.parse(seat)[0]] += self.period
            self.last_view[seat] = t
        if self.active:
            self.active.update_seen({**perc.signals, **perc.cues}, t)
        alerted = {r[1] for r in self.pipe.records}
        annotated = draw_hud(frame, perc.dets, self.pipe.episodes(), self.pipe.records, self.state, self.detail,
                             self.cond, t, self.pose(), alerted,
                             log_lines=self.decisions)
        point = self.goal if self.state in ("OBSERVE", "RE-OBSERVE") else "walking"
        new = self.pipe.step(t, perc, annotated, self.pose(), point, f"{self.state} {self.detail}".strip())
        if self.hud is not None:
            to_display(self.hud, annotated)
        if self.snapshots_s and t - self.last_snap >= self.snapshots_s:      # display snapshots (demo / debug)
            import cv2
            import numpy as np
            self.last_snap = t
            m = draw_map(self.pose(), [self.pose()[:2]] + list(self.waypoints), alerted,
                         [k[0] for k, _, _, _, a in self.pipe.episodes() if not a], self.blocked_xy,
                         torso=self.g1.torso_yaw(), size=(304, 540))
            (self.out / "snapshots").mkdir(exist_ok=True)
            cv2.imwrite(str(self.out / "snapshots" / f"{t:06.1f}s.jpg"), np.hstack([annotated, m]),
                        [cv2.IMWRITE_JPEG_QUALITY, 80])
        if self.viewfile is not None:
            self.viewfile.write(f"{t:.3f}\t{' '.join(sorted(perc.present))}\n")
        if perc.signals:
            keys = " ".join(f"{k[0]}|{k[1]}|{v:.2f}" for k, v in perc.signals.items())
            self.sigfile.write(f"{t:.3f}\t{keys}\n")
        if t - self.last_trace >= 1.0:
            self.last_trace = t
            x, y, yaw = self.pose()
            models = Counter(s.model for s in seen)
            self.trace.write(f"{t:.1f}\t{self.state}\t{self.detail}\t{x:.2f}\t{y:.2f}\t{yaw:.2f}\t"
                             f"{self.g1.torso_yaw():.2f}\t{self.goal}\t{len(seen)}\t{dict(models)}\t"
                             f"{sorted(perc.signals)}\n")
            self.trace.flush()
        if self.minimap is not None:
            cands = [k[0] for k, _, _, _, a in self.pipe.episodes() if not a]
            path = [self.pose()[:2]] + list(self.waypoints)
            tgt = H.student_xy(self.reobs["seat"]) if self.reobs else None
            to_display(self.minimap, draw_map(self.pose(), path, alerted, cands, self.blocked_xy, target=tgt,
                                              torso=self.g1.torso_yaw()))
        return seen, new

    def _obstacle_ahead(self, seen):
        x, y, yaw = self.pose()
        for s in seen:
            if s.model not in ("obstacle", "invigilator"):
                continue
            d = math.dist((x, y), s.pos[:2])
            ang = abs((math.atan2(s.pos[1] - y, s.pos[0] - x) - yaw + math.pi) % (2 * math.pi) - math.pi)
            if s.model == "obstacle" and d < 2.6 and ang < 0.6:
                if any(math.dist(s.pos[:2], b) < 0.6 for b in self.blocked_xy):
                    continue                       # already known and routed around
                return "obstacle", s.pos[:2]
            if s.model == "invigilator" and d < 1.4 and ang < 0.7:
                return "invigilator", s.pos[:2]
        return None, None

    # ------------------------------------------------------------ main loop
    def step(self):
        if not self.g1.step():
            return False
        t = self.t()
        self.state_s[self.state] += self.g1.dt
        seen = []
        if t - self.last_frame_t >= self.period - 1e-6:
            self.last_frame_t = t
            seen, _ = self._perceive(t)
        walking = self.state in ("PATROL",) or (self.state == "RE-OBSERVE" and self.reobs and self.reobs["t_arrived"] is None)
        if walking and seen:
            what, where = self._obstacle_ahead(seen)
            if what == "obstacle":
                self._blocked(where)
                return True
            if what == "invigilator":
                if self.wait_since is None:
                    self.wait_since = t
                    self.g1.stop()
                    self.pipe.observe(t, "walking", "wait", "invigilator in the aisle ahead")
                if t - self.wait_since < 6.0:
                    self.detail = "invigilator ahead"
                    return True
            elif self.wait_since is not None:
                self.wait_since = None
                self._next_waypoint()
        getattr(self, f"_do_{self.state.lower().replace('-', '_')}")(t)
        return True

    def _blocked(self, where):
        t = self.t()
        self.g1.stop()
        a, b = self.prev_node, self.next_node
        edge = self.graph.edge_at(*where, tol=0.4) or ((a, b) if a and b else None)
        if edge:
            self.graph.block(*edge)
        self.blocked_xy.append(tuple(where))
        self.graph.add_temp("HERE", self.pose()[:2], [a] if a else [])
        ok = self.graph.shortest_path("HERE", self.goal) is not None
        self.blocks.append({"t": round(t, 1), "at": [round(c, 2) for c in where], "edge": list(edge or []),
                            "goal": self.goal, "rerouted": ok})
        self.pipe.observe(t, "walking", "blocked_aisle",
                          f"obstacle at ({where[0]:.1f}, {where[1]:.1f}); {'re-routing to' if ok else 'skipping'} {self.goal}")
        self._set("BLOCKED", "aisle - re-routing" if ok else f"aisle - skipping {self.goal}", hold=SHOW_S)
        self._after_block = ok
        if ok:
            self._plan(self.goal, start="HERE")
        self.graph.remove("HERE")

    def _do_blocked(self, t):
        if t < self.until:
            return
        if getattr(self, "_after_block", False) and self.waypoints:
            self._set("RE-OBSERVE" if self.reobs else "PATROL", f"-> {self.goal}")
            self._next_waypoint()
        elif self.reobs:
            self._finish_reobs("rejected (unreachable)")
        else:
            self._next_patrol()

    def _do_wait(self, t):
        self._set("PATROL", f"-> {self.goal}")

    def _watched(self, t):
        w = sorted(self.pipe.watch_seats(t), key=lambda x: -x[1])
        return w[0][0] if w else None

    def _walk_torso(self, t):
        """Walking towards the front the camera would only see the backs of heads: look sideways at the
        neighbouring columns instead (torso +-1.3 rad, switching sides every 4 s). A student whose first head
        turn PROCTA holds is kept in view instead."""
        seat = self._watched(t)
        if seat is not None:
            from active import torso_yaw_to
            self.g1.turn_torso(torso_yaw_to(self.pose(), seat))
            return
        if self.g1.is_moving() and math.cos(self.pose()[2]) > 0.5:
            self.g1.turn_torso(WALK_LOOK if int(t / 4.0) % 2 == 0 else -WALK_LOOK)
        else:
            self.g1.turn_torso(0.0)

    def _do_patrol(self, t):
        self._walk_torso(t)
        if self.active is not None and t - self.last_pause >= PAUSE_EVERY_S and self.g1.is_moving():
            # walking away from an unconfirmed candidate = leaving it unconfirmed: stop and look (v2)
            c, reason = self.active.pick(candidates_from(self.pipe.episodes(), t), self.pose(), t, leaving=True)
            if c is not None and reason != "occluded":
                from active import torso_yaw_to
                self.g1.stop()
                self.last_pause, self.pause_kind = t, "pause"
                self.t_arrived, self.extended = t, 0.0
                self.g1.turn_torso(torso_yaw_to(self.pose(), c.seat))
                self._set("OBSERVE", f"pause: {c.seat} ({reason})", hold=PAUSE_S)
                self.pipe.observe(t, "walking", "pause", f"{c.seat} {c.key[1]}: {reason}")
                self.active.tries[c.key] = self.active.tries.get(c.key, 0) + 1     # the pause is its cheap look
                self.pauses += 1
                return
        if self._advance():
            self.pause_kind = "point"
            if self.strategy in ("overview", "multiview") and self.goal in self.views:
                self.sweep_t0, self.look_until, self.view_since = t, -1.0, t
                self._set("OVERVIEW", "sweeping the hall")
                self.pipe.observe(t, self.goal, "arrive", f"overview from {self.goal}")
                return
            self._set("OBSERVE", f"at {self.goal}", hold=DWELL_S)
            self.t_arrived, self.extended, self.torso_goal = t, 0.0, -SWEEP
            self.pipe.observe(t, self.goal, "arrive", f"dwell at {self.goal}")

    def _do_overview(self, t):
        """Strategy overview: sweep the whole hall from the front. Condition C investigates an
        unconfirmed candidate: one look (torso to the seat), then walk to the best point if needed."""
        if t < self.look_until:
            return                                     # looking at a seat
        ph = 2 * math.pi * (t - self.sweep_t0) / _R["overview_sweep_period_s"]
        if self.active is None:
            self.g1.turn_torso(_R["overview_sweep_rad"] * math.sin(ph))
            self.detail = "sweeping the hall"
            return
        cands = candidates_from(self.pipe.episodes(), t)
        watched = self._watched(t)
        if watched is not None:                       # only a walk (phone suspicion) interrupts the watch
            cands = [c for c in cands if c.key[1] in self.active.beside or c.seat == watched]
        act = self.active.decide(cands, self.pose(), t, self.goal, 0.0, leaving=True)
        if act[0] == "extend" and watched is not None and act[1] != watched:
            act = ("none",)
        if act[0] == "extend":
            _, seat, yaw, reason = act
            self.g1.turn_torso(yaw)
            self.look_until = t + PAUSE_S
            self.looks += 1
            self.detail = f"look: {seat} ({reason})"
            self.log(t, f"{seat}: {reason} -> look ({PAUSE_S:.1f} s)")
            self.pipe.observe(t, self.goal, "look", f"{seat}: {reason}")
            return
        if act[0] == "goto":
            _, seat, point, reason, key = act
            self._start_reobs(t, seat, point, reason, key, "from the overview")
            return
        watch = sorted(self.pipe.watch_seats(t), key=lambda w: -w[1])
        if watch:                                      # a first head turn: keep the camera on that student
            from active import torso_yaw_to
            seat = watch[0][0]
            if not self.detail.startswith(f"watching {seat}"):
                self.log(t, f"{seat}: head turned once -> keep watching (up to 25 s)")
            self.g1.turn_torso(torso_yaw_to(self.pose(), seat))
            self.detail = f"watching {seat} (head turned once)"
            return
        if self.strategy == "multiview" and t - self.view_since >= VIEW_DWELL_S:
            nxt = self._best_view(t, exclude=self.goal if t - self.view_since >= VIEW_MAX_DWELL_S else None)
            prev = self.goal
            if nxt != prev and self._plan(nxt):
                self.log(t, f"overview: {prev} -> {nxt} (new angle on the students not seen for longest)")
                self.view_moves.append({"t": round(t, 1), "from": prev, "to": nxt})
                self.g1.turn_torso(0.0)
                self._set("PATROL", f"-> {nxt} (overview)")
                return
        self.g1.turn_torso(_R["overview_sweep_rad"] * math.sin(ph))
        self.detail = f"sweeping the hall from {self.goal}"

    def _view_value(self, vp, t):
        """How much new information a viewpoint gives: the students it sees well (in front of it, within
        VIEW_MAX_M), each weighted by how long ago it was last seen and by the quality of the view (close,
        facing the student, few students in between: navigation.view_score)."""
        x, y, _ = H.PERMITTED_POINTS[vp]
        v = 0.0
        for seat in H.seat_ids():
            sx, sy = H.student_xy(seat)
            d = math.dist((x, y), (sx, sy))
            if sx > x - 0.3 or d > VIEW_MAX_M:          # behind the camera, or too far
                continue
            stale = 2.0 + min(t - self.last_view.get(seat, -1e9), VIEW_STALE_CAP_S)
            v += stale * math.exp(0.35 * N.view_score((x, y), seat))
        return v

    def _best_view(self, t, exclude=None):
        here = self.graph.nearest(*self.pose()[:2])
        best, best_v = self.goal if self.goal in self.views else "P0", -1e9
        for vp in self.views:
            if vp == exclude:
                continue
            path = self.graph.shortest_path(here, vp)
            if path is None:
                continue
            v = self._view_value(vp, t) - 6.0 * self.graph.length(path)    # walking costs time unseen
            if v > best_v:
                best, best_v = vp, v
        return best

    def _start_reobs(self, t, seat, point, reason, key, origin):
        self.reobs = {"seat": seat, "key": key, "point": point, "reason": reason, "t_start": t,
                      "t_arrived": None, "from": origin}
        self.pipe.observe(t, "walking", "reobserve", f"{seat} {key[1]}: {reason}; going to {point}")
        path = self.graph.shortest_path(self.graph.nearest(*self.pose()[:2]), point)
        self.log(t, f"{seat} {key[1]}: {reason} -> walk to {point} ({self.graph.length(path):.0f} m)")
        self._plan(point)
        self._set("RE-OBSERVE", f"{seat} -> {point}")

    def log(self, t, text):
        """Decision log shown on the in-sim display."""
        self.decisions.append(f"{t:5.1f}s  {text}")
        self.decisions = self.decisions[-5:]
        self.decfile.write(f"{t:.2f}\t{text}\n")
        self.decfile.flush()

    def _resume_route(self):
        self.pause_kind = "point"
        self.g1.turn_torso(0.0)
        if self._plan(self.goal):
            self._set("PATROL", f"-> {self.goal}")
        else:
            self._next_patrol()

    def _do_observe(self, t):
        if self.extended == 0.0 and self.pause_kind == "point":
            self.g1.turn_torso(-SWEEP if t - self.t_arrived < DWELL_S / 2 else SWEEP)
        if t < self.until:
            return
        if self.active is None:
            self.g1.turn_torso(0.0)
            self._next_patrol()
            return
        cands = candidates_from(self.pipe.episodes(), t)
        here = self.goal if self.pause_kind == "point" else None
        act = self.active.decide(cands, self.pose(), t, here, self.extended, leaving=True)
        if act[0] == "extend":
            _, seat, yaw, reason = act
            self.extended += 2.0
            self.extends += 1
            self.g1.turn_torso(yaw)
            self._set("OBSERVE", f"extend: {seat} ({reason})", hold=2.0)
            return
        if act[0] == "goto":
            _, seat, point, reason, key = act
            self.reobs = {"seat": seat, "key": key, "point": point, "reason": reason, "t_start": t,
                          "t_arrived": None, "from": self.goal}
            self.pipe.observe(t, self.goal, "reobserve", f"{seat} {key[1]}: {reason}; going to {point}")
            self.g1.turn_torso(0.0)
            self._plan(point)
            self._set("RE-OBSERVE", f"{seat} -> {point}")
            return
        if self.pause_kind == "pause":
            self._resume_route()
            return
        self.g1.turn_torso(0.0)
        self._next_patrol()

    def _tilt(self, t):
        """Experiment: looking at a lap from beside the desk needs the camera tilted down (the default pitch
        shows the image down to ~28 deg below eye level, a lap 1 m away is ~33 deg down)."""
        r = self.reobs
        near = r is not None and r["key"][1] in self.active.beside and \
            math.dist(self.pose()[:2], H.student_xy(r["seat"])) < 2.2
        self.g1.tilt_camera(LAP_PITCH if near else _R["camera_pitch_rad"])

    def _do_re_observe(self, t):
        r = self.reobs
        self._tilt(t)
        if r["t_arrived"] is None:
            # keep the camera on the target while walking there: the episode keeps accumulating
            rel = ((N.facing(self.pose()[:2], H.student_xy(r["seat"])) - self.pose()[2] + math.pi) % (2 * math.pi)) - math.pi
            self.g1.turn_torso(rel)
            alerted = {(rec[1], rec[2]) for rec in self.pipe.records}
            if self.active.outcome(r["key"], t, r["t_start"], alerted) == "confirmed":
                self.g1.stop()
                self._finish_reobs("confirmed")
                return
            if self._advance():
                r["t_arrived"] = t
                self.g1.turn_torso(N.facing(self.pose()[:2], H.student_xy(r["seat"])) - self.pose()[2])
                self._set("RE-OBSERVE", f"watching {r['seat']}")
            return
        self.g1.turn_torso(((N.facing(self.pose()[:2], H.student_xy(r["seat"])) - self.pose()[2] + math.pi)
                            % (2 * math.pi)) - math.pi)
        alerted = {(rec[1], rec[2]) for rec in self.pipe.records}
        out = self.active.outcome(r["key"], t, r["t_arrived"], alerted)
        if out != "watching":
            self._finish_reobs(out)

    def _finish_reobs(self, outcome):
        t, r = self.t(), self.reobs
        r.update(outcome=outcome, t_end=round(t, 1), duration=round(t - r["t_start"], 1))
        self.reobservations.append({k: (list(v) if isinstance(v, tuple) else v) for k, v in r.items()})
        kind = "reobserve_confirmed" if outcome == "confirmed" else "reobserve_rejected"
        self.pipe.observe(t, r["point"], kind, f"{r['seat']} {r['key'][1]}: {outcome}")
        self.reobs = None
        self._tilt(t)
        self.active.settle(r["seat"], t, outcome)
        self.log(t, f"{r['seat']} {r['key'][1]}: {outcome.upper()} after {t - r['t_start']:.0f} s")
        self.g1.turn_torso(0.0)
        self._set("CONFIRMED" if outcome == "confirmed" else "REJECTED", f"{r['seat']} {r['key'][1]}", hold=SHOW_S)

    def _do_confirmed(self, t):
        if t >= self.until:
            self._next_patrol()

    _do_rejected = _do_confirmed

    def metrics(self):
        return {"condition": self.cond, "strategy": self.strategy, "looks": self.looks,
                "distance_walked_m": round(self.g1.distance_walked, 2),
                "patrol_loops": self.loops,
                "observation_seat_seconds_per_row": {r: round(v, 1) for r, v in sorted(self.row_seat_s.items())},
                "time_in_state_s": {k: round(v, 1) for k, v in self.state_s.items()},
                "dwell_extensions": self.extends, "pauses": self.pauses, "reobservations": self.reobservations,
                "reobservations_confirmed": sum(r["outcome"] == "confirmed" for r in self.reobservations),
                "blocked_aisles": self.blocks,
                "blocked_recoveries": sum(b["rerouted"] for b in self.blocks), "alerts": self.pipe.n_alerts,
                "viewpoint_moves": self.view_moves}

    def close(self):
        self.trace.close()
        self.sigfile.close()
        self.decfile.close()
        if self.viewfile is not None:
            self.viewfile.close()
        self.pipe.close(self.t(), self.metrics())
