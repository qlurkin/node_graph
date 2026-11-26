"""Decorations for the ends of the links.

They are drawn in the color and the line width of their link. The hollow ones are
filled with the fill of the link, or else of the graph (white by default).
"""

from __future__ import annotations

from dataclasses import replace

from .core import Point
from .style import resolve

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
        f'fill="{resolve().stroke}"/>'
    )


def hollow_arrow(tip: Point, direction: Point) -> str:
    """Draw an empty triangular arrowhead, like the end of a BPMN message flow.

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
        f"{_hollow()}/>"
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
    return f'<circle cx="{x + dx * r:g}" cy="{y + dy * r:g}" r="{r}" fill="{resolve().stroke}"/>'


def hollow_circle(tip: Point, direction: Point) -> str:
    """Draw an empty circle that touches the end of the link.

    It is the start of a BPMN message flow.

    Args:
        tip: Point where the circle touches the node.
        direction: Unit vector pointing from the tip toward the link.

    Returns:
        The SVG of the circle.
    """
    (x, y), (dx, dy) = tip, direction
    r = WIDTH
    return f'<circle cx="{x + dx * r:g}" cy="{y + dy * r:g}" r="{r}" {_hollow()}/>'


def _hollow() -> str:
    """Attributes of a hollow end: outlined like the link, but never dashed."""
    return replace(resolve(), dash=None).shape_attrs()
