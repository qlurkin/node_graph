"""Labels externes (xlabel) des nœuds: emprise et dessin."""

from __future__ import annotations

from dataclasses import dataclass

from .core import Node, Point, Shape
from .decorations import text_size, text_svg


@dataclass
class Extents:
    """Distances depuis le centre du nœud jusqu'aux bords de son emprise."""

    left: float
    right: float
    top: float
    bottom: float


def label_offset(node: Node, shape: Shape) -> Point:
    """Position du centre du xlabel relativement au centre du nœud."""
    assert node.xlabel is not None
    lw, lh = text_size(node.xlabel)
    dx, dy = node.xpos.vector
    return (
        dx * (shape.width / 2 + node.xgap + lw / 2),
        dy * (shape.height / 2 + node.xgap + lh / 2),
    )


def extents(node: Node, shape: Shape) -> Extents:
    """Emprise du nœud et de son xlabel éventuel."""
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


def xlabel_svg(node: Node, shape: Shape, cx: float, cy: float) -> str:
    if node.xlabel is None:
        return ""
    ox, oy = label_offset(node, shape)
    return text_svg(node.xlabel, cx + ox, cy + oy)
