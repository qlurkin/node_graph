"""Decorations for the ends of the links."""

from __future__ import annotations

from .core import Point

SIZE = 10
WIDTH = 4


def arrow(tip: Point, direction: Point) -> str:
    """Draw a filled triangular arrowhead.

    Args:
        tip: Point of the arrowhead.
        direction: Unit vector pointing from the tip toward the link.

    Returns:
        The SVG of the arrowhead.
    """
    (x, y), (dx, dy) = tip, direction
    bx, by = x + dx * SIZE, y + dy * SIZE
    px, py = -dy * WIDTH, dx * WIDTH
    return (
        f'<polygon points="{x:g},{y:g} {bx + px:g},{by + py:g} {bx - px:g},{by - py:g}" '
        f'fill="black"/>'
    )


def circle(tip: Point, direction: Point) -> str:
    """Draw a filled circle that touches the end of the link.

    Args:
        tip: Point where the circle touches the node.
        direction: Unit vector pointing from the tip toward the link.

    Returns:
        The SVG of the circle.
    """
    (x, y), (dx, dy) = tip, direction
    r = WIDTH
    return f'<circle cx="{x + dx * r:g}" cy="{y + dy * r:g}" r="{r}" fill="black"/>'
