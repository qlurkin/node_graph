"""Room to reserve in the grid so that the links can pass.

The links are first routed with a minimal clearance. Whenever a segment passes too
close to a node (less than ``clear``), the layout is asked to move the rows (or
columns) involved apart, so that the final routing has a corridor wide enough and
does not need detours.
"""

from __future__ import annotations

import itertools
from bisect import bisect_right
from collections.abc import Sequence

from .core import Node, Point, Rect, Routing
from .layout import Layout

EPS = 1e-6
Pairs = dict[tuple[int, int], float]


def _anchors(positions: dict[int, float], c: float) -> tuple[int, int] | None:
    """Find the rows (or columns) that surround a coordinate.

    Args:
        positions: Position of each row (or column).
        c: The coordinate.

    Returns:
        The indices ``(before, after)`` of the closest row at or before ``c`` and of
        the closest one at or after ``c`` (equal when ``c`` is on a row), or None if
        ``c`` is outside of the grid.
    """
    keys = sorted(positions)
    coords = [positions[k] for k in keys]
    i = bisect_right(coords, c + EPS) - 1
    if i < 0:
        return None
    if abs(coords[i] - c) < EPS:
        return keys[i], keys[i]
    return (keys[i], keys[i + 1]) if i + 1 < len(keys) else None


def _run_needs(
    positions: dict[int, float],
    index: dict[Node, int],
    runs: Sequence[tuple[float, float, float]],
    spans: dict[Node, tuple[float, float, float, float]],
    clear: float,
) -> Pairs:
    """Compute the distances to impose between rows so that segments clear the nodes.

    The code is written for horizontal segments and rows; columns are handled by
    swapping the axes.

    Args:
        positions: Position of each row.
        index: Row of each node.
        runs: ``(y, start, end)`` of each segment.
        spans: ``(start, end, top, bottom)`` of the box of each node, in the same
            axes as ``runs``.
        clear: Required clearance between a segment and a node.

    Returns:
        The minimum distance to impose between pairs of rows.
    """
    out: Pairs = {}
    for c, a, b in runs:
        anchors = _anchors(positions, c)
        if anchors is None:
            continue
        upper, lower = anchors
        for n, (n0, n1, before, after) in spans.items():
            if min(b, n1) - max(a, n0) <= EPS:
                continue  # the segment does not run along this node
            if c <= before + EPS:  # the node is after the segment
                gap, key, row = before - c, (upper, index[n]), index[n]
                ok = upper < row
            elif c >= after - EPS:  # the node is before the segment
                gap, key, row = c - after, (index[n], lower), index[n]
                ok = row < lower
            else:
                continue
            if ok and gap < clear - EPS:
                dist = abs(positions[key[1]] - positions[key[0]]) + clear - gap
                out[key] = max(out.get(key, 0.0), dist)
    return out


def _free_segments(pts: list[Point], stub: float) -> list[tuple[Point, Point]]:
    """Get the segments of a path, without its first and last ``stub`` units.

    Those units leave a node or enter one, and do not have to keep away from it.
    """
    segs = list(itertools.pairwise(pts))
    if not segs:
        return []

    def shorten(a: Point, b: Point, k: float) -> Point:
        length = abs(b[0] - a[0]) + abs(b[1] - a[1])
        t = min(k, length) / length if length else 0.0
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

    first, last = segs[0], segs[-1]
    segs[0] = (shorten(first[0], first[1], stub), first[1])
    last = segs[-1]
    segs[-1] = (last[0], shorten(last[1], last[0], stub))
    if len(segs) == 1:  # both ends are trimmed on the same segment
        a, b = pts[0], pts[-1]
        segs[0] = (shorten(a, b, stub), shorten(b, a, stub))
    return segs


def clearance_needs(
    lay: Layout, boxes: dict[Node, Rect], paths: Sequence[list[Point]], cfg: Routing
) -> tuple[Pairs, Pairs]:
    """Compute the distances to impose in the grid so that the links clear the nodes.

    Args:
        lay: The current layout.
        boxes: Footprint of each node.
        paths: Routed paths of the links.
        cfg: Routing parameters.

    Returns:
        The minimum distances to impose between pairs of rows and between pairs of
        columns.
    """
    h_runs: list[tuple[float, float, float]] = []
    v_runs: list[tuple[float, float, float]] = []
    for pts in paths:
        for (x0, y0), (x1, y1) in _free_segments(pts, cfg.stub):
            if y0 == y1 and x0 != x1:
                h_runs.append((y0, min(x0, x1), max(x0, x1)))
            elif x0 == x1 and y0 != y1:
                v_runs.append((x0, min(y0, y1), max(y0, y1)))
    rows = _run_needs(
        lay.rows,
        {n: n.row for n in boxes},
        h_runs,
        {n: (b[0], b[2], b[1], b[3]) for n, b in boxes.items()},
        cfg.clear,
    )
    cols = _run_needs(
        lay.cols,
        {n: n.col for n in boxes},
        v_runs,
        {n: (b[1], b[3], b[0], b[2]) for n, b in boxes.items()},
        cfg.clear,
    )
    return rows, cols


# A label to make room for: its rectangle, and the room to keep around it along x and
# along y.
LabelRoom = tuple[Rect, float, float]


# Something the labels of the links push away: its rectangle, and the row and the
# column it moves with (None: it cannot be pushed along that axis).
Pushable = tuple[Rect, int | None, int | None]


def node_pushables(boxes: dict[Node, Rect]) -> list[Pushable]:
    """The nodes, which move with their row and their column."""
    return [(b, n.row, n.col) for n, b in boxes.items()]


def label_needs(
    lay: Layout, items: Sequence[Pushable], labels: Sequence[LabelRoom]
) -> tuple[Pairs, Pairs]:
    """Compute the distances to impose in the grid so that the labels of the links fit.

    Everything too close to a label (a node, a side of a frame) is pushed away
    from it, along the axis that needs the smallest move: the rows (or columns)
    between the label and the item are moved apart. A label pushed on both sides,
    like a label between two nodes of the same row, asks for both moves at once.

    Args:
        lay: The current layout.
        items: What to push away from the labels.
        labels: The labels, with the room to keep around them.

    Returns:
        The minimum distances to impose between pairs of rows and between pairs of
        columns.
    """
    out: tuple[Pairs, Pairs] = ({}, {})
    grids = (lay.rows, lay.cols)
    for r, mx, my in labels:
        center = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
        # axis 0: rows (y), axis 1: columns (x)
        anchors = (_anchors(lay.rows, center[1]), _anchors(lay.cols, center[0]))
        pushes: dict[tuple[int, tuple[int, int]], list[float]] = {}
        for b, row, col in items:
            if not (
                r[0] - mx < b[2] and r[2] + mx > b[0] and r[1] - my < b[3] and r[3] + my > b[1]
            ):
                continue
            options = []
            for axis, (lo, hi, room, index) in enumerate(((1, 3, my, row), (0, 2, mx, col))):
                a = anchors[axis]
                if a is None or index is None:
                    continue
                c = center[1 - axis]
                if b[lo] >= c - EPS and a[0] < index:  # node after the label
                    options.append((r[hi] + room - b[lo], axis, (a[0], index), 1))
                elif b[hi] <= c + EPS and index < a[1]:  # node before the label
                    options.append((b[hi] + room - r[lo], axis, (index, a[1]), 0))
            if options:
                deficit, axis, key, side = min(options)
                push = pushes.setdefault((axis, key), [0.0, 0.0])
                push[side] = max(push[side], deficit)
        for (axis, key), (before, after) in pushes.items():
            pos = grids[axis]
            dist = pos[key[1]] - pos[key[0]] + before + after
            out[axis][key] = max(out[axis].get(key, 0.0), dist)
    return out


# A segment that must be longer: its start, its end, and the length it must have.
Stretch = tuple[Point, Point, float]


def stretch_needs(lay: Layout, stretches: Sequence[Stretch]) -> tuple[Pairs, Pairs]:
    """Compute the distances to impose in the grid so that segments get longer.

    The rows (or columns) at or beyond both ends of a segment are moved apart by
    the missing length. This gives room to a label longer than its segment.

    Args:
        lay: The current layout.
        stretches: The segments, with the length they must have.

    Returns:
        The minimum distances to impose between pairs of rows and between pairs of
        columns.
    """
    rows: Pairs = {}
    cols: Pairs = {}
    for a, b, length in stretches:
        horizontal = a[1] == b[1]
        axis = 0 if horizontal else 1
        lo, hi = sorted((a[axis], b[axis]))
        pos, out = (lay.cols, cols) if horizontal else (lay.rows, rows)
        first, last = _anchors(pos, lo), _anchors(pos, hi)
        if first is None or last is None or first[0] >= last[1]:
            continue
        key = (first[0], last[1])
        dist = pos[key[1]] - pos[key[0]] + length - (hi - lo)
        out[key] = max(out.get(key, 0.0), dist)
    return rows, cols
