"""Walking in the exam hall: an aisle graph with shortest paths, blocked aisles, and how good a
standpoint is for observing one seat.

Nodes lie on aisle centre lines (the sideways gaps between desk columns, the side aisles, the
front cross-aisle and the back area) and at the permitted observation points; every edge is a
straight walk along an aisle, so on any edge the robot stays >= 1 m from every student.
"""

import heapq
import math

import hall_layout as H


class AisleGraph:
    def __init__(self):
        self.pos = {}                 # node -> (x, y)
        self.adj = {}                 # node -> {node: length}
        self.blocked = set()          # frozenset({a, b}) edges that cannot be walked
        lines = list(H.GAP_Y) + list(H.SIDE_AISLE_Y)
        fx, bx = H.FRONT_AISLE_X, H.BACK_AISLE_X
        for i, y in enumerate(lines):
            self._node(f"F{i}", fx, y)
            self._node(f"B{i}", bx, y)
        for pid, (x, y, _) in {**H.PERMITTED_POINTS, **H.SIDE_POINTS}.items():
            self._node(pid, x, y)
        self._node("START", *H.ROBOT_START[:2])
        # edges along every aisle line (nodes sorted by x)
        for y in lines:
            on = sorted((n for n, (_, ny) in self.pos.items() if abs(ny - y) < 1e-6 and n != "START"),
                        key=lambda n: self.pos[n][0])
            for a, b in zip(on, on[1:]):
                self._edge(a, b)
        # front cross-aisle and back area (nodes sorted by y)
        for prefix in ("F", "B"):
            row = sorted((n for n in self.pos if n[0] == prefix and n[1:].isdigit()), key=lambda n: self.pos[n][1])
            for a, b in zip(row, row[1:]):
                self._edge(a, b)
        for n in [n for n in self.pos if n.startswith("B") and n[1:].isdigit()]:
            self._edge("START", n)            # the back area is open floor

    def _node(self, n, x, y):
        self.pos[n] = (x, y)
        self.adj.setdefault(n, {})

    def _edge(self, a, b):
        d = math.dist(self.pos[a], self.pos[b])
        self.adj[a][b] = self.adj[b][a] = d

    def add_temp(self, name, xy, neighbours):
        """A node at the robot's current position (e.g. stopped in front of a bag)."""
        self._node(name, *xy)
        for n in neighbours:
            self._edge(name, n)

    def remove(self, name):
        for n in list(self.adj.get(name, {})):
            self.adj[n].pop(name, None)
        self.adj.pop(name, None)
        self.pos.pop(name, None)

    def block(self, a, b):
        self.blocked.add(frozenset((a, b)))

    def edge_at(self, x, y, tol=0.3):
        """The walkable edge (a, b) whose segment passes within tol of (x, y), or None."""
        best = None
        for a, nb in self.adj.items():
            for b in nb:
                if a < b:
                    d = _seg_dist((x, y), self.pos[a], self.pos[b])
                    if d <= tol and (best is None or d < best[0]):
                        best = (d, a, b)
        return best[1:] if best else None

    def shortest_path(self, start, goal):
        """-> list of nodes from start to goal avoiding blocked edges, or None."""
        dist, prev, todo = {start: 0.0}, {}, [(0.0, start)]
        while todo:
            d, n = heapq.heappop(todo)
            if n == goal:
                path = [n]
                while n in prev:
                    n = prev[n]
                    path.append(n)
                return path[::-1]
            if d > dist.get(n, math.inf):
                continue
            for m, w in self.adj[n].items():
                if frozenset((n, m)) in self.blocked:
                    continue
                if d + w < dist.get(m, math.inf):
                    dist[m], prev[m] = d + w, n
                    heapq.heappush(todo, (d + w, m))
        return None

    def length(self, path):
        return sum(self.adj[a][b] for a, b in zip(path, path[1:])) if path else math.inf

    def nearest(self, x, y):
        return min(self.pos, key=lambda n: math.dist(self.pos[n], (x, y)))


def _seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L))
    return math.dist(p, (ax + t * dx, ay + t * dy))


def occluders(cam_xy, seat):
    """Students sitting close to the line of sight from cam_xy to the seat (between them)."""
    tx, ty = H.student_xy(seat)
    n = 0
    for s in H.seat_ids():
        if s == seat:
            continue
        sx, sy = H.student_xy(s)
        if math.dist(cam_xy, (sx, sy)) < math.dist(cam_xy, (tx, ty)) and _seg_dist((sx, sy), cam_xy, (tx, ty)) < 0.35:
            n += 1
    return n


def view_score(xy, seat):
    """Higher = better view of the seat from xy: close (but >= 1 m), in front of the student (face
    visible: students face +x), few students in between."""
    sx, sy = H.student_xy(seat)
    d = math.dist(xy, (sx, sy))
    if d < H.MIN_STUDENT_DIST:
        return -math.inf
    front = (xy[0] - sx) / d                    # 1 = straight in front, -1 = behind
    return 2.0 * front - 0.35 * d - 1.5 * occluders(xy, seat)


def best_point_for(seat, candidates=None):
    """Permitted observation point with the best view of the seat."""
    cands = candidates or list(H.PERMITTED_POINTS)
    return max(cands, key=lambda p: view_score(H.PERMITTED_POINTS[p][:2], seat))


def facing(xy_from, xy_to):
    return math.atan2(xy_to[1] - xy_from[1], xy_to[0] - xy_from[0])
