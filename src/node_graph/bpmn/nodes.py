"""Nodes of BPMN diagrams: tasks, gateways and events.

Gateways and events have colors of their own, which the ``style`` of the node
overrides (``start(style=Style(fill="#bbdefb"))``), but not the style of the graph.
"""

from __future__ import annotations

from typing import Any

from .. import Node, node
from ..core import Decoration, Shape
from ..decorations import rounded_box
from ..style import Style, resolve

GATE_SIZE = 44
EVENT_SIZE = 36
GATE_FILL = "#ffe97f"


def _gate(symbol: str) -> Decoration:
    """Create the decoration of a gateway: a yellow square standing on its corner.

    The symbol is drawn in the color of the outline.

    Args:
        symbol: SVG of the symbol inside, centered on ``(0, 0)``.

    Returns:
        A node decoration, which ignores the content of the node.
    """

    def decoration(_content: str) -> Shape:
        s = GATE_SIZE

        def draw(cx: float, cy: float) -> str:
            corners = [(cx, cy - s / 2), (cx + s / 2, cy), (cx, cy + s / 2), (cx - s / 2, cy)]
            pts = " ".join(f"{px:g},{py:g}" for px, py in corners)
            st = resolve(Style(fill=GATE_FILL, width=1.5))
            return (
                f'<polygon points="{pts}" {st.shape_attrs()}/>'
                f'<g transform="translate({cx:g} {cy:g})" stroke="{st.stroke}" stroke-width="4" '
                f'stroke-linecap="butt" fill="none">{symbol}</g>'
            )

        return Shape(s, s, draw)

    return decoration


_CROSS_X = '<path d="M -8 -8 L 8 8 M -8 8 L 8 -8"/>'
_CROSS_PLUS = '<path d="M -12 0 L 12 0 M 0 -12 L 0 12"/>'


def _event(stroke: str, fill: str, width: float) -> Decoration:
    """Create the decoration of an event: a circle without content."""

    def decoration(_content: str) -> Shape:
        r = EVENT_SIZE / 2

        def draw(cx: float, cy: float) -> str:
            st = resolve(Style(stroke=stroke, fill=fill, width=width))
            assert st.width is not None
            return f'<circle cx="{cx:g}" cy="{cy:g}" r="{r - st.width / 2:g}" {st.shape_attrs()}/>'

        return Shape(EVENT_SIZE, EVENT_SIZE, draw)

    return decoration


def task(content: str = "", **kwargs: Any) -> Node:
    """Create a task: a rectangle with rounded corners.

    Args:
        content: Text of the task.
        **kwargs: Options of :func:`node_graph.node` (``xlabel``, ``xpos``, ``xgap``,
            ``style``).

    Returns:
        The new node.
    """
    return node(content, rounded_box(radius=8), **kwargs)


def xor_gate(**kwargs: Any) -> Node:
    """Create an exclusive gateway: a yellow diamond with a large cross.

    Args:
        **kwargs: Options of :func:`node_graph.node` (``xlabel``, ``xpos``, ``xgap``,
            ``style``).

    Returns:
        The new node.
    """
    return node("", _gate(_CROSS_X), **kwargs)


def and_gate(**kwargs: Any) -> Node:
    """Create a parallel gateway: a yellow diamond with a large plus sign.

    Args:
        **kwargs: Options of :func:`node_graph.node` (``xlabel``, ``xpos``, ``xgap``,
            ``style``).

    Returns:
        The new node.
    """
    return node("", _gate(_CROSS_PLUS), **kwargs)


def start(**kwargs: Any) -> Node:
    """Create a start event: a green circle.

    Args:
        **kwargs: Options of :func:`node_graph.node` (``xlabel``, ``xpos``, ``xgap``,
            ``style``).

    Returns:
        The new node.
    """
    return node("", _event("#2e7d32", "#a5d6a7", 2), **kwargs)


def end(**kwargs: Any) -> Node:
    """Create an end event: a red circle with a thick outline.

    Args:
        **kwargs: Options of :func:`node_graph.node` (``xlabel``, ``xpos``, ``xgap``,
            ``style``).

    Returns:
        The new node.
    """
    return node("", _event("#c62828", "#ef9a9a", 4), **kwargs)
