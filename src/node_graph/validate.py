"""Checks that reject graphs that would be drawn wrong.

Without them, such graphs are rendered anyway: nodes on top of each other, nodes
drawn outside their lane, or inside a frame they do not belong to.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterator
from typing import TYPE_CHECKING

from .core import Graph, LayoutError, Node, Rect

if TYPE_CHECKING:
    from .frames import Frame


def describe(node: Node) -> str:
    """Describe a node for an error message: its text and its grid cell."""
    text = node.content or node.xlabel
    cell = f"row {node.row}, col {node.col}"
    if not text:
        return f"node at ({cell})"
    first = text.split("\n")[0]
    if len(first) > 30 or "\n" in text:
        first = first[:30] + "…"
    return f"node {first!r} ({cell})"


def frame_name(frame: Frame) -> str:
    """Describe a frame for an error message."""
    return f"{type(frame).__name__.lower()} {frame.label!r}" if frame.label else "unnamed frame"


def ancestors(frame: Frame | None) -> Iterator[Frame]:
    """The frame itself and the frames that enclose it, innermost first."""
    while frame is not None:
        yield frame
        frame = frame.parent


def _check_cells(g: Graph) -> None:
    seen: dict[tuple[int, int], Node] = {}
    for n in g.nodes:
        other = seen.setdefault((n.row, n.col), n)
        if other is not n:
            raise LayoutError(
                f"{describe(n)} is in the same cell as {describe(other)}: "
                "place it with .below(), .right_of(), .delta(), ..."
            )


def check_graph(g: Graph) -> None:
    """Check the structure of a graph, before its layout.

    Args:
        g: The graph.

    Raises:
        LayoutError: Two nodes are in the same cell, or a frame rejects its
            contents (see :meth:`Frame.check`).
    """
    _check_cells(g)
    for f in g.frames:
        f.check(g)


def _overlap(a: Rect, b: Rect) -> bool:
    """Whether the interiors of two rectangles overlap."""
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def check_frames(g: Graph, boxes: dict[Node, Rect], rects: dict[Frame, Rect]) -> None:
    """Check the frames once they are placed.

    Args:
        g: The graph.
        boxes: Footprint of each node, external label included.
        rects: Rectangle of each non-empty frame.

    Raises:
        LayoutError: A node is drawn inside a frame it does not belong to, or two
            frames that are not nested overlap.
    """
    for f, r in rects.items():
        for n in g.nodes:
            if f not in ancestors(n.frame) and _overlap(boxes[n], r):
                raise LayoutError(
                    f"{describe(n)} does not belong to {frame_name(f)} but would be drawn "
                    "inside it: move it away, or create it inside the frame's `with` block"
                )
    for (f, rf), (h, rh) in itertools.combinations(rects.items(), 2):
        nested = f in ancestors(h) or h in ancestors(f)
        if not nested and _overlap(rf, rh):
            raise LayoutError(
                f"{frame_name(f)} and {frame_name(h)} overlap: move their nodes apart, "
                "or nest one frame in the other"
            )
