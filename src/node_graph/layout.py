"""Layout: computes the position of the nodes on a compact grid."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from .core import Graph, Node, Shape
from .labels import extents


def _solve(
    indices: list[int], constraints: dict[tuple[int, int], float], gap: float
) -> dict[int, float]:
    """Compute the positions of the rows (or columns) of the grid.

    The grid covers every index between the smallest and the largest, each one at
    least ``gap`` away from the previous one. A constraint ``(a, b) -> d`` stretches
    the grid: ``pos[b] - pos[a] >= d`` (with ``a < b``).

    Args:
        indices: Indices of the rows (or columns) that hold nodes.
        constraints: Minimum distances between pairs of indices.
        gap: Minimum distance between consecutive indices.

    Returns:
        The position of each index.
    """
    pos: dict[int, float] = {}
    for k in range(min(indices), max(indices) + 1):
        lower = [pos[a] + d for (a, b), d in constraints.items() if b == k]
        pos[k] = max([pos[k - 1] + gap, *lower]) if k - 1 in pos else 0.0
    return pos


@dataclass
class Layout:
    """Result of the layout.

    Attributes:
        placed: ``(x, y, shape)`` of each node, ``(x, y)`` being its center.
        rows: Y coordinate of each row of the grid.
        cols: X coordinate of each column of the grid.
    """

    placed: dict[Node, tuple[float, float, Shape]] = field(default_factory=dict)
    rows: dict[int, float] = field(default_factory=dict)
    cols: dict[int, float] = field(default_factory=dict)


def layout(
    g: Graph,
    row_min: Mapping[tuple[int, int], float] = {},
    col_min: Mapping[tuple[int, int], float] = {},
) -> Layout:
    """Compute the position of the nodes of a graph.

    Nodes of the same row are aligned on y, nodes of the same column on x. The grid
    is spaced by at least the gaps of the graph, and stretches to fit the nodes.

    Args:
        g: The graph.
        row_min: Minimum distance between pairs of rows ``(a, b)``. This is the room
            reserved for the routing corridors.
        col_min: Minimum distance between pairs of columns ``(a, b)``.

    Returns:
        The layout.
    """
    if not g.nodes:
        return Layout()
    cells = {n: (n.row, n.col) for n in g.nodes}
    shapes = {n: n.decoration(n.content) for n in g.nodes}
    ext = {n: extents(n, shapes[n]) for n in g.nodes}

    # 1) Y axis: the grid is spaced by gap, and stretches for the nodes of a same column.
    rows = [n.row for n in g.nodes]
    cy_constraints = {}
    for a in g.nodes:
        for b in g.nodes:
            (ra, ca), (rb, cb) = cells[a], cells[b]
            if ca == cb and ra < rb:
                d = ext[a].bottom + ext[b].top + g.gapy
                key = (ra, rb)
                cy_constraints[key] = max(cy_constraints.get(key, 0), d)
    # Rows (and columns) must stay free: a link that leaves the center of a node runs
    # along the row of that node, which therefore must not cross neighboring nodes.
    for r in range(min(rows), max(rows)):
        d = max(
            max((ext[n].bottom for n in g.nodes if n.row == r), default=0),
            max((ext[n].top for n in g.nodes if n.row == r + 1), default=0),
        )
        cy_constraints[(r, r + 1)] = max(cy_constraints.get((r, r + 1), 0), d + g.routing.clear)
    for key, d in row_min.items():
        cy_constraints[key] = max(cy_constraints.get(key, 0), d)
    ypos = _solve(rows, cy_constraints, g.gapy)
    y = {n: ypos[cells[n][0]] for n in g.nodes}

    # 2) X axis: same, for the nodes that overlap vertically.
    cols = [n.col for n in g.nodes]
    cx_constraints = {}
    for a in g.nodes:
        for b in g.nodes:
            (ra, ca), (rb, cb) = cells[a], cells[b]
            if ca >= cb:
                continue
            overlap_y = (
                y[a] + ext[a].bottom + g.gapy > y[b] - ext[b].top
                and y[b] + ext[b].bottom + g.gapy > y[a] - ext[a].top
            )
            if overlap_y:
                d = ext[a].right + ext[b].left + g.gapx
                key = (ca, cb)
                cx_constraints[key] = max(cx_constraints.get(key, 0), d)
    for c in range(min(cols), max(cols)):
        d = max(
            max((ext[n].right for n in g.nodes if n.col == c), default=0),
            max((ext[n].left for n in g.nodes if n.col == c + 1), default=0),
        )
        cx_constraints[(c, c + 1)] = max(cx_constraints.get((c, c + 1), 0), d + g.routing.clear)
    for key, d in col_min.items():
        cx_constraints[key] = max(cx_constraints.get(key, 0), d)
    xpos = _solve(cols, cx_constraints, g.gapx)

    placed = {n: (xpos[cells[n][1]], y[n], shapes[n]) for n in g.nodes}
    return Layout(placed, ypos, xpos)
