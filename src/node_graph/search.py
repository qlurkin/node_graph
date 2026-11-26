"""Search of an orthogonal path (A*) that avoids obstacles and routed links."""

from __future__ import annotations

import heapq
import itertools
from collections.abc import Sequence
from math import inf

from .core import Direction, Point, Rect, Routing

Segment = tuple[Point, Point]

CENTER = 0.0005  # very small preference for centered corridors (tie-breaker)
EPS = 1e-6
MAX_EXPANSIONS = 30_000  # beyond this, the search gives up (a fallback path is used)

DIRS = (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST)
State = tuple[int, int, int]  # x index, y index, index of the last direction


def _key(v: float) -> float:
    """Round a coordinate so that it can be used as a dictionary key."""
    return round(v, 3)


def _coords(edges: list[float], extra: list[float], pivots: list[float]) -> list[float]:
    """Build the sorted candidate coordinates of one axis of the search grid.

    The grid has the given coordinates and the middle of consecutive ones among
    ``edges`` and ``pivots``.
    """
    base = sorted({_key(v) for v in [*edges, *pivots]})
    mids = [(a + b) / 2 for a, b in itertools.pairwise(base)]
    return sorted({_key(v) for v in [*base, *mids, *extra]})


def corners(segs: Sequence[Segment]) -> set[Point]:
    """Find the corners of some links: points where a horizontal and a vertical segment end.

    Crossings are only detected strictly inside segments. A link that reaches such a
    corner without overlapping either of its legs just touches the other link, which
    looks like a crossing once the corners are rounded: it must be counted as one.

    Args:
        segs: Segments of the links.

    Returns:
        The corners, with rounded coordinates.
    """
    h_ends: set[Point] = set()
    v_ends: set[Point] = set()
    for a, b in segs:
        ends = h_ends if a[1] == b[1] else v_ends
        ends.update((_key(p[0]), _key(p[1])) for p in (a, b))
    return h_ends & v_ends


def _inside(p: Point, r: Rect) -> bool:
    """Whether a point is strictly inside a rectangle."""
    return r[0] + EPS < p[0] < r[2] - EPS and r[1] + EPS < p[1] < r[3] - EPS


def find_path(
    s: Point,
    d0: Direction,
    e: Point,
    d1: Direction,
    obstacles: Sequence[Rect],
    pivots: Sequence[Rect],
    used: Sequence[Segment],
    cfg: Routing,
    clear: float,
) -> tuple[list[Point], float] | None:
    """Find the cheapest orthogonal path between two points.

    The path leaves ``s`` in the direction ``d0`` and arrives at ``e`` without making
    a U-turn with respect to ``d1`` (the link then continues toward ``-d1``). The
    cost is made of the length, the bends, and the overlaps and crossings with the
    links already routed. The search is an A* on a grid made of the sides of the
    ``pivots`` and of some corridors next to them.

    Args:
        s: Start point.
        d0: Direction of the first move.
        e: End point.
        d1: Direction opposite to the last move that is not allowed, see above.
        obstacles: Rectangles the path must not cross.
        pivots: Rectangles whose sides, and surroundings, give the coordinates of
            the corridors.
        used: Segments of the links already routed, to avoid.
        cfg: Routing parameters.
        clear: Clearance around the obstacles, which is already included in
            ``obstacles``. It can be smaller than ``cfg.clear``.

    Returns:
        The path and its cost, or None if there is none (or if the search was
        abandoned).
    """
    obstacles = [r for r in obstacles if not _inside(s, r) and not _inside(e, r)]
    ks = range(cfg.tracks + 1)
    used_x = [p[0] for seg in used for p in seg]
    used_y = [p[1] for seg in used for p in seg]
    xs = _coords(
        [v for r in pivots for v in (r[0], r[2])],
        [
            v
            for r in pivots
            for k in ks
            for v in (r[0] - clear - k * cfg.track, r[2] + clear + k * cfg.track)
        ],
        [s[0], e[0], (s[0] + e[0]) / 2, *used_x],
    )
    ys = _coords(
        [v for r in pivots for v in (r[1], r[3])],
        [
            v
            for r in pivots
            for k in ks
            for v in (r[1] - clear - k * cfg.track, r[3] + clear + k * cfg.track)
        ],
        [s[1], e[1], (s[1] + e[1]) / 2, *used_y],
    )
    xi = {v: i for i, v in enumerate(xs)}
    yi = {v: i for i, v in enumerate(ys)}
    nx, ny = len(xs), len(ys)

    # Blocked edges: block_h[j][i] for (i, j)-(i+1, j), block_v[i][j] for (i, j)-(i, j+1).
    block_h = [bytearray(nx - 1) for _ in range(ny)]
    block_v = [bytearray(ny - 1) for _ in range(nx)]
    for o in obstacles:
        i0, i1 = xi[_key(o[0])], xi[_key(o[2])]
        j0, j1 = yi[_key(o[1])], yi[_key(o[3])]
        for j in range(j0 + 1, j1):
            block_h[j][i0:i1] = b"\x01" * (i1 - i0)
        for i in range(i0 + 1, i1):
            block_v[i][j0:j1] = b"\x01" * (j1 - j0)

    # Existing segments, indexed by row / column of the grid.
    used_h: dict[int, list[tuple[float, float]]] = {}
    used_v: dict[int, list[tuple[float, float]]] = {}
    for (x0, y0), (x1, y1) in used:
        if y0 == y1:
            used_h.setdefault(yi[_key(y0)], []).append((min(x0, x1), max(x0, x1)))
        elif x0 == x1:
            used_v.setdefault(xi[_key(x0)], []).append((min(y0, y1), max(y0, y1)))
    used_corners = {(xi[x], yi[y]) for x, y in corners(used)}

    mid_x, mid_y = (s[0] + e[0]) / 2, (s[1] + e[1]) / 2
    edge_cache: dict[int, float] = {}

    def edge_cost(x: int, y: int, nd: int) -> float:
        """Cost (without bend) of the edge leaving (x, y) toward nd; -1 if it is blocked."""
        key = (x * ny + y) * 4 + nd
        cached = edge_cache.get(key)
        if cached is not None:
            return cached
        cost = _edge_cost(x, y, nd)
        edge_cache[key] = cost
        return cost

    def _edge_cost(x: int, y: int, nd: int) -> float:
        if nd == 1 or nd == 3:  # horizontal move
            nxt = x + 1 if nd == 1 else x - 1
            if not 0 <= nxt < nx or block_h[y][min(x, nxt)]:
                return -1
            xa, xb, yy = xs[x], xs[nxt], ys[y]
            lo, hi = min(xa, xb), max(xa, xb)
            overlap = sum(max(0.0, min(hi, b) - max(lo, a)) for a, b in used_h.get(y, ()))
            crossing = (nxt, y) in used_corners or any(
                a + EPS < yy < b - EPS for a, b in used_v.get(nxt, ())
            )
            length, centered = hi - lo, abs(yy - mid_y)
        else:
            nxt = y + 1 if nd == 2 else y - 1
            if not 0 <= nxt < ny or block_v[x][min(y, nxt)]:
                return -1
            ya, yb, xx = ys[y], ys[nxt], xs[x]
            lo, hi = min(ya, yb), max(ya, yb)
            overlap = sum(max(0.0, min(hi, b) - max(lo, a)) for a, b in used_v.get(x, ()))
            crossing = (x, nxt) in used_corners or any(
                a + EPS < xx < b - EPS for a, b in used_h.get(nxt, ())
            )
            length, centered = hi - lo, abs(xx - mid_x)
        cost = length + CENTER * centered + cfg.overlap * overlap
        return cost + cfg.cross if crossing else cost

    start: State = (xi[_key(s[0])], yi[_key(s[1])], DIRS.index(d0))
    gx, gy = xi[_key(e[0])], yi[_key(e[1])]
    goal_x, goal_y = xs[gx], ys[gy]
    forbidden = DIRS.index(d1)  # arriving at e in this direction would be a U-turn
    straight_in = DIRS.index(d1.opposite)  # arrival direction without a final bend
    steps = tuple((n, int(DIRS[n].vector[0]), int(DIRS[n].vector[1])) for n in range(4))

    counter = itertools.count()
    best: dict[State, float] = {start: 0.0}
    parent: dict[State, State] = {}
    h0 = abs(xs[start[0]] - goal_x) + abs(ys[start[1]] - goal_y)
    heap = [(h0, next(counter), 0.0, start)]
    expansions = 0
    while heap:
        _, _, g, state = heapq.heappop(heap)
        if g > best.get(state, inf):
            continue
        expansions += 1
        if expansions > MAX_EXPANSIONS:
            return None
        x, y, d = state
        if x == gx and y == gy and d != forbidden:
            path = [state]
            while path[-1] in parent:
                path.append(parent[path[-1]])
            return _compress([(xs[a], ys[b]) for a, b, _ in reversed(path)]), g
        for nd, vx, vy in steps:
            if nd == (d + 2) % 4:
                continue  # no U-turn
            c = edge_cost(x, y, nd)
            if c < 0:
                continue
            nxs, nys = x + vx, y + vy
            ng = g + c + (cfg.bend if nd != d else 0)
            if nxs == gx and nys == gy and nd != straight_in:
                ng += cfg.bend
            nstate = (nxs, nys, nd)
            if ng < best.get(nstate, inf):
                best[nstate] = ng
                parent[nstate] = state
                f = ng + abs(xs[nxs] - goal_x) + abs(ys[nys] - goal_y)
                heapq.heappush(heap, (f, next(counter), ng, nstate))
    return None


def _compress(pts: list[Point]) -> list[Point]:
    """Remove the intermediate points of straight lines."""
    out = pts[:1]
    for i in range(1, len(pts) - 1):
        a, b, c = out[-1], pts[i], pts[i + 1]
        if not (a[0] == b[0] == c[0] or a[1] == b[1] == c[1]):
            out.append(b)
    return [*out, *pts[-1:]]
