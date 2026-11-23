from __future__ import annotations

from .core import Point

SIZE = 10
WIDTH = 4


def arrow(tip: Point, direction: Point) -> str:
    """Triangle plein. `tip` est la pointe, `direction` le vecteur unitaire
    allant de la pointe vers l'arrière de la flèche (côté lien)."""
    (x, y), (dx, dy) = tip, direction
    bx, by = x + dx * SIZE, y + dy * SIZE
    px, py = -dy * WIDTH, dx * WIDTH
    return (
        f'<polygon points="{x:g},{y:g} {bx + px:g},{by + py:g} {bx - px:g},{by - py:g}" '
        f'fill="black"/>'
    )


def circle(tip: Point, direction: Point) -> str:
    (x, y), (dx, dy) = tip, direction
    r = WIDTH
    return f'<circle cx="{x + dx * r:g}" cy="{y + dy * r:g}" r="{r}" fill="black"/>'
