"""Routing of the links: choice of the sides, global optimization, SVG path."""

from __future__ import annotations

import itertools
from collections.abc import Sequence
from math import hypot, inf
from typing import NamedTuple

from .core import Direction, Point, Rect, Routing
from .linklabels import LabelSpec, PlacedLabel, label_conflicts, place_labels
from .search import DIRS, MIN_TURNS, Segment, corners, find_path


def anchor_point(center: Point, size: Point, a: Direction) -> Point:
    """Compute the point of a side of a rectangle where the links attach.

    Args:
        center: Center of the rectangle.
        size: ``(width, height)`` of the rectangle.
        a: Side of the rectangle.

    Returns:
        The middle point of that side.
    """
    (x, y), (w, h), (dx, dy) = center, size, a.vector
    return (x + dx * w / 2, y + dy * h / 2)


def auto_dirs(p: Point, q: Point) -> tuple[Direction, Direction]:
    """Choose the natural sides for a link between two nodes.

    The sides that face each other along the main axis of the vector from one
    center to the other are chosen.

    Args:
        p: Center of the source node.
        q: Center of the target node.

    Returns:
        The side of the source and the side of the target.
    """
    dx, dy = q[0] - p[0], q[1] - p[1]
    if abs(dx) >= abs(dy):
        return (Direction.EAST, Direction.WEST) if dx >= 0 else (Direction.WEST, Direction.EAST)
    return (Direction.SOUTH, Direction.NORTH) if dy >= 0 else (Direction.NORTH, Direction.SOUTH)


def _offset(p: Point, a: Direction, d: float) -> Point:
    return (p[0] + a.vector[0] * d, p[1] + a.vector[1] * d)


def _simplify(pts: list[Point]) -> list[Point]:
    """Remove duplicate points and intermediate points of straight lines.

    The coordinates are first rounded like those of the search grid. Otherwise,
    floating point noise (``1102.6000000000001`` vs ``1102.6``) keeps a useless
    vertex in the middle of a straight line, and another link can cross the line
    exactly at that vertex without the crossing being counted.
    """
    pts = [(round(x, 3), round(y, 3)) for x, y in pts]
    dedup = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]

    def collinear(a: Point, b: Point, c: Point) -> bool:
        return (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1])

    out = list(dedup[:1])
    for i in range(1, len(dedup) - 1):
        if not collinear(out[-1], dedup[i], dedup[i + 1]):
            out.append(dedup[i])
    return out + dedup[-1:]


SIGN_EPS = 1e-3  # coordinates closer than this are aligned (paths are rounded to 1e-3)
FALLBACK_COST = 1e9  # cost of a fallback path: always worse than a path that is found


def _stub(p: Point, d: Direction, rects: Sequence[Rect], stub: float) -> float:
    """Compute the length of the first segment of a link.

    It is ``stub``, reduced to half the distance to the first rectangle met in the
    direction ``d`` when that rectangle is closer.
    """
    dx, dy = d.vector
    dists = [
        (r[0] - p[0] if dx > 0 else p[0] - r[2])
        if dx and r[1] < p[1] < r[3]
        else (r[1] - p[1] if dy > 0 else p[1] - r[3])
        if dy and r[0] < p[0] < r[2]
        else -1
        for r in rects
    ]
    hits = [v for v in dists if v >= 0]
    return min(stub, min(hits) / 2) if hits else stub


def _route_fixed(
    p0: Point,
    d0: Direction,
    p1: Point,
    d1: Direction,
    src: Rect,
    dst: Rect,
    others: Sequence[Rect],
    used: Sequence[Segment],
    cfg: Routing,
    clear: float,
    bound: float = inf,
) -> tuple[list[Point], float]:
    """Route a link with given sides.

    Args:
        p0: Start of the link, on the source node.
        d0: Side of the source node the link leaves from.
        p1: End of the link, on the target node.
        d1: Side of the target node the link arrives at.
        src: Rectangle of the source node.
        dst: Rectangle of the target node.
        others: Rectangles of the other nodes, which are obstacles.
        used: Segments of the links already routed.
        cfg: Routing parameters.
        clear: Clearance around the obstacles.
        bound: Cost to beat. When no path is cheaper, a fallback path with the
            cost ``FALLBACK_COST`` is returned.

    Returns:
        The orthogonal path from ``p0`` to ``p1``, and its cost (the cost of the
        search plus the length of the first and last segments).
    """
    s = _offset(p0, d0, _stub(p0, d0, [dst, *others], cfg.stub))
    e = _offset(p1, d1, _stub(p1, d1, [src, *others], cfg.stub))
    inflated = [(r[0] - clear, r[1] - clear, r[2] + clear, r[3] + clear) for r in others]
    stubs = hypot(s[0] - p0[0], s[1] - p0[1]) + hypot(e[0] - p1[0], e[1] - p1[1])
    found = find_path(
        s, d0, e, d1, [src, dst, *inflated], [src, dst, *others], used, cfg, clear, bound - stubs
    )
    if found is None:
        return _simple_route(p0, d0, p1, d1, s, e), FALLBACK_COST
    path, cost = found
    return _simplify([p0, *path, p1]), cost + stubs


def _simple_route(
    p0: Point, d0: Direction, p1: Point, d1: Direction, s: Point, e: Point
) -> list[Point]:
    """Build a fallback path that ignores the obstacles."""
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


def rounded_path(pts: list[Point], radius: float) -> str:
    """Build the SVG path data of an orthogonal path with rounded corners.

    The radius of a corner is reduced when the segments around it are short.

    Args:
        pts: Points of the path.
        radius: Radius of the corners.

    Returns:
        The value of the ``d`` attribute of an SVG ``path``.
    """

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


class Request(NamedTuple):
    """Data needed to route a link.

    Attributes:
        src: Rectangle of the source node.
        dst: Rectangle of the target node.
        others: Rectangles of the other nodes.
        d0: Side of the source node imposed by the user, or None to choose it.
        d1: Side of the target node imposed by the user, or None to choose it.
        labels: Labels of the link, placed once it is routed.
        decorations: Whether the start and the end of the link have a decoration.
        src_blocked: Side of the source node the link cannot leave from, unless
            imposed: the side of its external label.
        dst_blocked: Same, for the target node.
    """

    src: Rect
    dst: Rect
    others: Sequence[Rect]
    d0: Direction | None = None
    d1: Direction | None = None
    labels: Sequence[LabelSpec] = ()
    decorations: tuple[bool, bool] = (False, False)
    src_blocked: Direction | None = None
    dst_blocked: Direction | None = None


class Routed(NamedTuple):
    """Result of the routing of all the links.

    Attributes:
        paths: Points of the path of each link.
        labels: Placed labels of each link.
        fallbacks: Indices of the links for which no path was found: their path
            ignores the obstacles.
    """

    paths: list[list[Point]]
    labels: list[list[PlacedLabel]]
    fallbacks: set[int]


MAX_PASSES = 3


def segments(pts: list[Point]) -> list[Segment]:
    """Get the segments of a path."""
    return list(itertools.pairwise(pts))


def conflicts(pts: list[Point], others: Sequence[Segment]) -> int:
    """Count the crossings, overlaps and corner touches between a path and some segments."""

    def pair(a: Segment, b: Segment) -> int:
        (ax0, ay0), (ax1, ay1) = a
        (bx0, by0), (bx1, by1) = b
        a_hor, b_hor = ay0 == ay1, by0 == by1
        if a_hor == b_hor:  # parallel: overlap over a non-zero length
            if a_hor and ay0 == by0:
                return int(min(max(ax0, ax1), max(bx0, bx1)) > max(min(ax0, ax1), min(bx0, bx1)))
            if not a_hor and ax0 == bx0:
                return int(min(max(ay0, ay1), max(by0, by1)) > max(min(ay0, ay1), min(by0, by1)))
            return 0
        (hx0, hy, hx1), (vx, vy0, vy1) = (
            ((ax0, ay0, ax1), (bx0, by0, by1)) if a_hor else ((bx0, by0, bx1), (ax0, ay0, ay1))
        )
        return int(min(hx0, hx1) < vx < max(hx0, hx1) and min(vy0, vy1) < hy < max(vy0, vy1))

    def on(c: Point, seg: Segment) -> bool:
        (x0, y0), (x1, y1) = seg
        return min(x0, x1) <= c[0] <= max(x0, x1) and min(y0, y1) <= c[1] <= max(y0, y1)

    touches = sum(any(on(c, seg) for seg in segments(pts)) for c in corners(others))
    return sum(pair(a, b) for a in segments(pts) for b in others) + touches


def min_cost(p0: Point, d0: Direction, p1: Point, d1: Direction, cfg: Routing) -> float:
    """Lower bound of the cost of a link with given sides, without side penalties.

    The link leaves ``p0`` in the direction ``d0`` and enters ``p1`` in the direction
    opposite to ``d1``: its length is at least the Manhattan distance, and it makes
    at least the number of turns that such a path requires.
    """
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    sx = (dx > SIGN_EPS) - (dx < -SIGN_EPS)
    sy = (dy > SIGN_EPS) - (dy < -SIGN_EPS)
    turns = MIN_TURNS[DIRS.index(d0)][DIRS.index(d1.opposite)][sx + 1][sy + 1]
    return abs(dx) + abs(dy) + cfg.bend * turns


def _candidates(
    given: Direction | None, natural: Direction, blocked: Direction | None = None
) -> list[Direction]:
    """List the sides to try.

    This is the given side, or else all the sides but the one that turns its back
    on the other node and the blocked one, the natural side first.
    """
    if given is not None:
        return [given]
    sides = [natural, *(d for d in Direction if d not in (natural, natural.opposite))]
    return [d for d in sides if d != blocked] or sides


def route_request(req: Request, used: Sequence[Segment], cfg: Routing, clear: float) -> list[Point]:
    """Find the best path for a link, see :func:`_route_request`."""
    return _route_request(req, used, cfg, clear)[0]


def _route_request(
    req: Request, used: Sequence[Segment], cfg: Routing, clear: float
) -> tuple[list[Point], float]:
    """Find the best path for a link.

    The sides that are not imposed are chosen among all the possible combinations,
    by minimizing the cost, plus ``cfg.side`` for each side that is not natural.

    Args:
        req: The link to route.
        used: Segments of the links already routed.
        cfg: Routing parameters.
        clear: Clearance around the nodes.

    Returns:
        The points of the path, and its cost. A cost of at least ``FALLBACK_COST``
        means that no path was found: the path then ignores the obstacles.
    """
    c0 = ((req.src[0] + req.src[2]) / 2, (req.src[1] + req.src[3]) / 2)
    c1 = ((req.dst[0] + req.dst[2]) / 2, (req.dst[1] + req.dst[3]) / 2)
    nat0, nat1 = auto_dirs(c0, c1)
    # no path can be shorter than the Manhattan distance between the nodes
    lower_bound = max(0.0, req.dst[0] - req.src[2], req.src[0] - req.dst[2]) + max(
        0.0, req.dst[1] - req.src[3], req.src[1] - req.dst[3]
    )
    best: tuple[float, list[Point]] | None = None
    for d0 in _candidates(req.d0, nat0, req.src_blocked):
        for d1 in _candidates(req.d1, nat1, req.dst_blocked):
            p0 = anchor_point(c0, (req.src[2] - req.src[0], req.src[3] - req.src[1]), d0)
            p1 = anchor_point(c1, (req.dst[2] - req.dst[0], req.dst[3] - req.dst[1]), d1)
            penalty = cfg.side * ((req.d0 is None and d0 != nat0) + (req.d1 is None and d1 != nat1))
            # only a path cheaper than the best one so far is of interest
            bound = inf if best is None else best[0] - 1e-9 - penalty
            if min_cost(p0, d0, p1, d1, cfg) > bound + 1e-6:
                continue  # these sides cannot do better: no need to search
            pts, cost = _route_fixed(
                p0, d0, p1, d1, req.src, req.dst, req.others, used, cfg, clear, bound
            )
            cost += penalty
            if best is None or cost < best[0] - 1e-9:
                best = (cost, pts)
            if best[0] <= lower_bound + 1e-6:
                return best[1], best[0]  # optimal: no need to try other sides
    assert best is not None
    return best[1], best[0]


def route_all(
    requests: Sequence[Request],
    cfg: Routing,
    nodes: Sequence[Rect],
    clear: float | None = None,
    borders: Sequence[Segment] = (),
) -> Routed:
    """Route all the links and place their labels.

    A first pass routes the links in order, each one avoiding the previous ones and
    their labels; the labels of a link are placed as soon as it is routed. Then
    every link that has conflicts (crossings or overlaps with other links,
    collisions of labels) is routed again, taking **all** the other links and labels
    into account (rip-up and reroute), as long as this reduces its conflicts. Each
    accepted replacement decreases the total number of conflicts, so the procedure
    converges.

    Args:
        requests: The links to route.
        cfg: Routing parameters.
        nodes: Rectangles of the nodes and of their external labels, which the
            labels of the links avoid.
        clear: Clearance around the nodes and the labels. Defaults to ``cfg.clear``.
        borders: Lines drawn by the frames, which the labels of the links avoid
            like the lines of the other links (the links themselves cross them).

    Returns:
        The paths and the labels of the links, in the order of the requests.
    """
    clear = cfg.clear if clear is None else clear
    paths: list[list[Point]] = []
    labels: list[list[PlacedLabel]] = []
    failed: set[int] = set()

    def route(i: int, used: Sequence[Segment], others: Sequence[Rect]) -> tuple:
        req = requests[i]
        req = req._replace(others=[*req.others, *others])  # labels are obstacles too
        pts, cost = _route_request(req, used, cfg, clear)
        placed = place_labels(pts, req.labels, req.decorations, nodes, [*used, *borders], others)
        return pts, placed, cost >= FALLBACK_COST

    for i in range(len(requests)):
        used = [seg for p in paths for seg in segments(p)]
        pts, placed, fallback = route(i, used, [lb.rect for ls in labels for lb in ls])
        paths.append(pts)
        labels.append(placed)
        if fallback:
            failed.add(i)

    def score(i: int, pts: list[Point], placed: list[PlacedLabel], used, others) -> int:
        lines = [*used, *borders]
        return conflicts(pts, used) + label_conflicts(pts, placed, nodes, lines, others)

    for _ in range(MAX_PASSES):
        changed = False
        for i in range(len(requests)):
            used = [seg for j, p in enumerate(paths) if j != i for seg in segments(p)]
            others = [lb.rect for j, ls in enumerate(labels) if j != i for lb in ls]
            before = score(i, paths[i], labels[i], used, others)
            if before == 0:
                continue
            pts, placed, fallback = route(i, used, others)
            if score(i, pts, placed, used, others) < before:
                paths[i], labels[i] = pts, placed
                changed = True
                if fallback:
                    failed.add(i)
                else:
                    failed.discard(i)
        if not changed:
            break
    return Routed(paths, labels, failed)
