"""Finds lines that lie on each other. Only geometry, all in millimetres, without Inkscape."""
import math
from collections import defaultdict

NEAR = 0.05  # closer than this, the beam hits the same place
SHORT = 0.3  # a shorter overlap does not matter


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def at(seg, t):
    """The point at t (0 to 1) of a curve with four points."""
    a, b, c, d = seg
    u = 1 - t
    return tuple(u * u * u * a[i] + 3 * u * u * t * b[i] + 3 * u * t * t * c[i] + t * t * t * d[i] for i in (0, 1))


def is_straight(seg):
    a, b, c, d = seg
    length = dist(a, d)
    if length < 1e-6:
        return False
    for p in (b, c):
        along = ((p[0] - a[0]) * (d[0] - a[0]) + (p[1] - a[1]) * (d[1] - a[1])) / length
        away = abs((p[0] - a[0]) * (d[1] - a[1]) - (p[1] - a[1]) * (d[0] - a[0])) / length
        if away > 0.005 or along < -0.005 or along > length + 0.005:
            return False
    return True


def line(a, b):
    """A straight line as a curve."""
    return (a, tuple(a[i] + (b[i] - a[i]) / 3 for i in (0, 1)), tuple(a[i] + (b[i] - a[i]) * 2 / 3 for i in (0, 1)), b)


def without(whole, holes):
    """The parts of the interval `whole` that no hole covers."""
    parts, start = [], whole[0]
    for a, b in sorted(holes):
        if a > start:
            parts.append((start, min(a, whole[1])))
        start = max(start, b)
    if start < whole[1]:
        parts.append((start, whole[1]))
    return [(a, b) for a, b in parts if b - a > NEAR]


class Cuts:
    """Remembers every line that was cut and says which part of a new one is there already."""

    def __init__(self):
        self.straight = defaultdict(list)
        self.curves = defaultdict(list)

    def add(self, seg):
        """Returns (length that is cut twice, the parts of the line that are new)."""
        return self._straight(seg) if is_straight(seg) else self._curve(seg)

    def _straight(self, seg):
        a, b = seg[0], seg[3]
        length = dist(a, b)
        angle = math.atan2(b[1] - a[1], b[0] - a[0]) % math.pi
        steps = 360  # half a degree each
        slot = round(angle / math.pi * steps)
        # A post every millimetre and at both ends. An overlap begins at an end of one of the two lines,
        # and there the other line has a post within half a millimetre: in one of the four nearest squares.
        n = max(1, math.ceil(length))
        posts = [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]
        squares = {(math.floor(x + i), math.floor(y + j)) for x, y in posts for i in (-0.5, 0.5) for j in (-0.5, 0.5)}
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        seen, holes = set(), []
        for x, y in squares:
            for s in (slot - 1, slot, slot + 1):
                for other in self.straight.get((s % steps, x, y), ()):
                    if id(other) in seen:
                        continue
                    seen.add(id(other))
                    along = [(p[0] - a[0]) * ux + (p[1] - a[1]) * uy for p in other]
                    away = [(p[0] - a[0]) * uy - (p[1] - a[1]) * ux for p in other]
                    lo, hi = max(0.0, min(along)), min(length, max(along))
                    if hi - lo < min(SHORT, length * 0.9):
                        continue
                    # How far apart are they where they run beside each other?
                    span = along[1] - along[0]
                    if all(abs(away[0] + (away[1] - away[0]) * (t - along[0]) / span) < NEAR for t in (lo, hi)):
                        holes.append((0.0 if lo < NEAR else lo, length if hi > length - NEAR else hi))
        me = (a, b)
        for x, y in {(math.floor(x), math.floor(y)) for x, y in posts}:
            self.straight[(slot % steps, x, y)].append(me)
        if not holes:
            return 0.0, [seg]
        left = without((0.0, length), holes)
        point = lambda t: b if t == length else (a[0] + ux * t, a[1] + uy * t)
        return length - sum(hi - lo for lo, hi in left), [line(point(lo), point(hi)) for lo, hi in left]

    def _curve(self, seg):
        points = [at(seg, i / 4) for i in range(5)]
        if max(dist(points[0], p) for p in points) < NEAR:
            return 0.0, [seg]
        x, y = (int(v // 1) for v in points[2])
        for i in (x - 1, x, x + 1):
            for j in (y - 1, y, y + 1):
                for other in self.curves.get((i, j), ()):
                    for turned in (other, other[::-1]):
                        if all(dist(p, q) < NEAR for p, q in zip(points, turned)):
                            fine = [at(seg, i / 20) for i in range(21)]
                            return sum(dist(p, q) for p, q in zip(fine, fine[1:])), []
        self.curves[(x, y)].append(points)
        return 0.0, [seg]
