"""External labels (``xlabel``) of the nodes: footprint and drawing."""

from __future__ import annotations

from dataclasses import dataclass

from .core import Node, Point, Rect, Shape
from .text import text_size, text_svg


@dataclass
class Extents:
    """Distances from the center of a node to the sides of its footprint.

    The footprint is the bounding box of the node and of its external label.
    """

    left: float
    right: float
    top: float
    bottom: float


def label_offset(node: Node, shape: Shape) -> Point:
    """Position of the center of the external label relative to the node center."""
    assert node.xlabel is not None
    lw, lh = text_size(node.xlabel)
    dx, dy = node.xpos.vector
    return (
        dx * (shape.width / 2 + node.xgap + lw / 2),
        dy * (shape.height / 2 + node.xgap + lh / 2),
    )


def extents(node: Node, shape: Shape) -> Extents:
    """Compute the footprint of a node, including its external label if any."""
    e = Extents(shape.width / 2, shape.width / 2, shape.height / 2, shape.height / 2)
    if node.xlabel is None:
        return e
    lw, lh = text_size(node.xlabel)
    ox, oy = label_offset(node, shape)
    return Extents(
        left=max(e.left, lw / 2 - ox),
        right=max(e.right, lw / 2 + ox),
        top=max(e.top, lh / 2 - oy),
        bottom=max(e.bottom, lh / 2 + oy),
    )


def shape_rect(shape: Shape, cx: float, cy: float) -> Rect:
    """Rectangle of a node shape centered on ``(cx, cy)``, without its external label."""
    return (
        cx - shape.width / 2,
        cy - shape.height / 2,
        cx + shape.width / 2,
        cy + shape.height / 2,
    )


def xlabel_rect(node: Node, shape: Shape, cx: float, cy: float) -> Rect | None:
    """Rectangle of the external label of a node centered on ``(cx, cy)``, if any."""
    if node.xlabel is None:
        return None
    lw, lh = text_size(node.xlabel)
    ox, oy = label_offset(node, shape)
    x, y = cx + ox, cy + oy
    return (x - lw / 2, y - lh / 2, x + lw / 2, y + lh / 2)


def node_rects(node: Node, shape: Shape, cx: float, cy: float) -> list[Rect]:
    """What a node covers: its shape and, separately, its external label.

    Unlike the footprint (see :func:`extents`), this leaves free the corners of the
    bounding box that neither the shape nor the label cover.
    """
    xr = xlabel_rect(node, shape, cx, cy)
    return [shape_rect(shape, cx, cy), *([xr] if xr else [])]


def xlabel_svg(node: Node, shape: Shape, cx: float, cy: float) -> str:
    """Draw the external label of a node, centered on the node at ``(cx, cy)``."""
    if node.xlabel is None:
        return ""
    ox, oy = label_offset(node, shape)
    return text_svg(node.xlabel, cx + ox, cy + oy)
