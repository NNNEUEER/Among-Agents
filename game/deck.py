"""World coordinates are points on the floor, at the centre of a player's boots."""

import json
from heapq import heappop, heappush
from itertools import combinations
from math import dist


def inside(p, r):
    return r[0] <= p[0] <= r[2] and r[1] <= p[1] <= r[3]


def interval(a, b, rect):
    """Clip AB to an axis aligned box. Return the covered parameter interval."""
    lo, hi = 0.0, 1.0
    for i in (0, 1):
        d = b[i] - a[i]
        L, R = rect[i], rect[i + 2]
        if abs(d) < 1e-8:
            if not L - 1e-7 <= a[i] <= R + 1e-7:
                return None
        else:
            u, v = (L - a[i]) / d, (R - a[i]) / d
            lo, hi = max(lo, min(u, v)), min(hi, max(u, v))
            if hi + 1e-8 < lo:
                return None
    return lo, hi


class Deck:
    def __init__(self, folder):
        self.folder = folder
        self.data = data = json.loads((folder / "map.json").read_text("utf8"))
        self.name = data["name"]
        self.rooms = {r["name"]: r for r in data["rooms"]}
        self.tasks = {k: r["task"] for k, r in self.rooms.items() if "task" in r}
        self.floor = [f for r in self.rooms.values() for f in r["floor"]] + data["passages"]
        self.spawns = list(map(tuple, data["spawns"]))
        self.console = tuple(data["console"])
        self.radius = data["radius"]
        # A portal at the centre of every overlap. Connect only along open floor.
        nodes = {tuple(r["center"]) for r in self.rooms.values()}
        for a, b in combinations(self.floor, 2):
            x, y, X, Y = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
            if x <= X and y <= Y:
                nodes.add(((x + X) / 2, (y + Y) / 2))
        self.graph = {p: {} for p in nodes}
        for a, b in combinations(nodes, 2):
            if self.clear(a, b):
                self.graph[a][b] = self.graph[b][a] = dist(a, b)
        for p in self.spawns + [tuple(t["at"]) for t in self.tasks.values()] + list(nodes):
            if not self.route(self.console, p):
                raise ValueError(f"地图存在不可达点 {p}")

    def room(self, p):
        return next((n for n, r in self.rooms.items() if any(inside(p, f) for f in r["floor"])), "走廊")

    def clear(self, a, b):
        # Exact union coverage prevents diagonal wall cuts even at large step sizes.
        end = 0.0
        for lo, hi in sorted(z for r in self.floor if (z := interval(a, b, r))):
            if lo > end + 1e-7:
                break
            end = max(hi, end)
            if end >= 1 - 1e-7:
                return True
        return False

    def route(self, a, b):
        a, b = tuple(a), tuple(b)
        if self.clear(a, b):
            return [b]
        queue = [(0.0, a, [])]
        seen = set()
        while queue:
            cost, p, path = heappop(queue)
            if p in seen:
                continue
            if p == b:
                return path
            seen.add(p)
            edges = self.graph.get(p)
            if edges is None:
                edges = {q: dist(p, q) for q in self.graph if self.clear(p, q)}
            if self.clear(p, b):
                heappush(queue, (cost + dist(p, b), b, path + [b]))
            for q, length in edges.items():
                if q not in seen:
                    heappush(queue, (cost + length, q, path + [q]))
        return []
