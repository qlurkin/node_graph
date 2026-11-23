from __future__ import annotations

from .core import Graph, Node, Shape
from .labels import extents


def _solve(
    indices: list[int], constraints: dict[tuple[int, int], float], gap: float
) -> dict[int, float]:
    """Positions des lignes (ou colonnes) de la grille.

    La grille couvre tous les indices entre le min et le max, chacun espacé d'au
    moins `gap` du précédent. Les contraintes (a, b) -> d étirent la grille:
    pos[b] - pos[a] >= d (avec a < b).
    """
    pos: dict[int, float] = {}
    for k in range(min(indices), max(indices) + 1):
        lower = [pos[a] + d for (a, b), d in constraints.items() if b == k]
        pos[k] = max([pos[k - 1] + gap, *lower]) if k - 1 in pos else 0.0
    return pos


def layout(g: Graph) -> dict[Node, tuple[float, float, Shape]]:
    if not g.nodes:
        return {}
    cells = {n: (n.row, n.col) for n in g.nodes}
    shapes = {n: n.decoration(n.content) for n in g.nodes}
    ext = {n: extents(n, shapes[n]) for n in g.nodes}

    # 1) Axe Y: la grille est espacée de gap, et s'étire pour les nœuds d'une même colonne.
    rows = [n.row for n in g.nodes]
    cy_constraints = {}
    for a in g.nodes:
        for b in g.nodes:
            (ra, ca), (rb, cb) = cells[a], cells[b]
            if ca == cb and ra < rb:
                d = ext[a].bottom + ext[b].top + g.gapy
                key = (ra, rb)
                cy_constraints[key] = max(cy_constraints.get(key, 0), d)
    ypos = _solve(rows, cy_constraints, g.gapy)
    y = {n: ypos[cells[n][0]] for n in g.nodes}

    # 2) Axe X: idem, pour les nœuds qui se chevauchent verticalement.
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
    xpos = _solve(cols, cx_constraints, g.gapx)

    return {n: (xpos[cells[n][1]], y[n], shapes[n]) for n in g.nodes}
