from __future__ import annotations

import itertools
from math import hypot

from .core import Direction, Point

STUB = 15
RADIUS = 8


def anchor_point(center: Point, size: Point, a: Direction) -> Point:
    (x, y), (w, h), (dx, dy) = center, size, a.vector
    return (x + dx * w / 2, y + dy * h / 2)


def auto_dirs(p: Point, q: Point) -> tuple[Direction, Direction]:
    dx, dy = q[0] - p[0], q[1] - p[1]
    if abs(dx) >= abs(dy):
        return (Direction.EAST, Direction.WEST) if dx >= 0 else (Direction.WEST, Direction.EAST)
    return (Direction.SOUTH, Direction.NORTH) if dy >= 0 else (Direction.NORTH, Direction.SOUTH)


def _offset(p: Point, a: Direction, d: float) -> Point:
    return (p[0] + a.vector[0] * d, p[1] + a.vector[1] * d)


def _simplify(pts: list[Point]) -> list[Point]:
    dedup = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]

    def collinear(a: Point, b: Point, c: Point) -> bool:
        return (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1])

    out = list(dedup[:1])
    for i in range(1, len(dedup) - 1):
        if not collinear(out[-1], dedup[i], dedup[i + 1]):
            out.append(dedup[i])
    return out + dedup[-1:]


def route(p0: Point, d0: Direction, p1: Point, d1: Direction) -> list[Point]:
    s, e = _offset(p0, d0, STUB), _offset(p1, d1, STUB)
    if d0.horizontal and not d1.horizontal:
        mid = [(e[0], s[1])]
    elif not d0.horizontal and d1.horizontal:
        mid = [(s[0], e[1])]
    elif d0.horizontal:
        mx = (s[0] + e[0]) / 2
        mid = [(mx, s[1]), (mx, e[1])]
    else:
        my = (s[1] + e[1]) / 2
        mid = [(s[0], my), (e[0], my)]
    return _simplify([p0, s, *mid, e, p1])


def rounded_path(pts: list[Point], radius: float = RADIUS) -> str:
    def toward(a: Point, b: Point, d: float) -> Point:
        L = hypot(b[0] - a[0], b[1] - a[1])
        return (a[0] + (b[0] - a[0]) * d / L, a[1] + (b[1] - a[1]) * d / L)

    parts = [f"M {pts[0][0]:g} {pts[0][1]:g}"]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        r = min(
            radius,
            hypot(b[0] - a[0], b[1] - a[1]) / 2,
            hypot(c[0] - b[0], c[1] - b[1]) / 2,
        )
        p, q = toward(b, a, r), toward(b, c, r)
        parts.append(f"L {p[0]:g} {p[1]:g} Q {b[0]:g} {b[1]:g} {q[0]:g} {q[1]:g}")
    parts.append(f"L {pts[-1][0]:g} {pts[-1][1]:g}")
    return " ".join(parts)


def label_position(pts: list[Point]) -> Point:
    segs = list(itertools.pairwise(pts))
    a, b = max(segs, key=lambda s: hypot(s[1][0] - s[0][0], s[1][1] - s[0][1]))
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
