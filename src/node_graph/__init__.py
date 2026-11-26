"""NodeGraph: declare node graphs in Python and render them as SVG.

Typical usage::

    from node_graph import graph, node, link, save
    from node_graph.arrows import arrow

    graph(gap=40)
    a = node("A")
    b = node("B").right_of(a)
    link(a, b, end=arrow)
    save("graph.svg")

The functions of this module operate on a *current graph* that is created by
:func:`graph`. Nodes are placed on a grid of rows and columns; their actual
coordinates are computed when the graph is saved.

Every text (node contents, labels, frame labels) accepts inline formatting:
``**bold**``, ``*italic*``, ``__underline__`` and ```code```. See
:mod:`node_graph.text`.

Colors, line widths and dashes are set with a :class:`Style`, for the whole graph
or for a node, a link or a frame. See :mod:`node_graph.style`.
"""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

from .core import (
    Arrow,
    Decoration,
    Direction,
    Graph,
    LayoutError,
    Link,
    Node,
    Routing,
    RoutingWarning,
    current,
    reset,
)
from .decorations import plain
from .frames import Frame
from .render import render
from .style import Style

__all__ = [
    "Direction",
    "Frame",
    "LayoutError",
    "Link",
    "Node",
    "RoutingWarning",
    "Style",
    "chain",
    "graph",
    "link",
    "main",
    "node",
    "save",
]


def graph(
    gap: float = 30,
    gapx: float | None = None,
    gapy: float | None = None,
    *,
    margin: float = 20,
    style: Style | None = None,
    font_size: float = 14,
    clear: float = 8,
    track: float = 8,
    tracks: int = 2,
    stub: float = 15,
    radius: float = 8,
    bend: float = 20,
    overlap: float = 5,
    cross: float = 100,
    side: float = 10,
) -> Graph:
    """Start a new graph and make it the current one.

    Any graph previously started is discarded.

    Args:
        gap: Minimum spacing between consecutive grid rows and columns. It sets
            both ``gapx`` and ``gapy`` unless they are given.
        gapx: Minimum horizontal spacing. Defaults to ``gap``.
        gapy: Minimum vertical spacing. Defaults to ``gap``.
        margin: Margin around the drawing.
        style: Style of the whole graph: the colors and lines of all the elements
            that do not override them. See :mod:`node_graph.style`.
        font_size: Size of the font of all the texts. The nodes and the labels are
            sized accordingly.
        clear: Minimum distance between a link and a node.
        track: Distance between two parallel links sharing a corridor.
        tracks: Number of candidate tracks on each side of a node.
        stub: Length of the first and last segments of a link, which leave and
            enter a node perpendicularly.
        radius: Radius of the rounded corners of the links.
        bend: Routing cost of a bend, in length units.
        overlap: Routing cost, per length unit, of running over another link.
        cross: Routing cost of crossing another link.
        side: Routing cost of a node side that does not face the other node.
            It applies only to links whose ``start_dir`` or ``end_dir`` is not
            given.

    Returns:
        The new graph.
    """
    return reset(
        Graph(
            gapx=gap if gapx is None else gapx,
            gapy=gap if gapy is None else gapy,
            margin=margin,
            style=style or Style(),
            font_size=font_size,
            routing=Routing(clear, track, tracks, stub, radius, bend, overlap, cross, side),
        )
    )


def node(
    content: str = "",
    decoration: Decoration = plain,
    xlabel: str | None = None,
    xpos: Direction = Direction.NORTH,
    xgap: float = 5,
    style: Style | None = None,
) -> Node:
    """Create a node in the current graph.

    The node is placed at row 0, column 0. Use :meth:`Node.delta` or the
    directional methods (:meth:`Node.below`, :meth:`Node.right_of`, ...) to move
    it relative to another node. Nodes created inside a ``with Frame(...)``
    block belong to that frame.

    Args:
        content: Text of the node.
        decoration: Function that draws the node and computes its size, for
            example :func:`node_graph.decorations.rounded_box`.
        xlabel: External label, drawn next to the node. It takes room in the grid.
        xpos: Side of the node on which the external label is drawn.
        xgap: Distance between the node and its external label.
        style: Colors and lines of the node, for example
            ``Style(fill="#fdd", stroke="red")``.

    Returns:
        The new node.
    """
    nodes = current().nodes
    n = Node(
        content,
        decoration,
        xlabel=xlabel,
        xpos=xpos,
        xgap=xgap,
        frame=current().frame,
        style=style,
    )
    nodes.append(n)
    return n


def link(
    source: Node,
    target: Node,
    label: str | None = None,
    start: Arrow | None = None,
    end: Arrow | None = None,
    start_dir: Direction | None = None,
    end_dir: Direction | None = None,
    start_label: str | None = None,
    end_label: str | None = None,
    style: Style | None = None,
) -> Link:
    """Create a link between two nodes of the current graph.

    Links are orthogonal, with rounded corners. They are routed when the graph
    is saved, so as to avoid nodes and, as far as possible, other links.

    Args:
        source: Node where the link starts.
        target: Node where the link ends.
        label: Label drawn in the middle of the link.
        start: Decoration of the start of the link, for example
            :func:`node_graph.arrows.arrow`.
        end: Decoration of the end of the link.
        start_dir: Side of ``source`` the link leaves from. Chosen automatically
            when not given.
        end_dir: Side of ``target`` the link arrives at. Chosen automatically
            when not given.
        start_label: Label drawn near the start of the link.
        end_label: Label drawn near the end of the link.
        style: Color, width and dashes of the link, for example
            ``Style(dash="6 4")``. Its ``text`` color applies to its labels.

    Returns:
        The new link.
    """
    new_link = Link(
        source, target, label, start, end, start_dir, end_dir, start_label, end_label, style
    )
    current().links.append(new_link)
    return new_link


def chain(
    *nodes: Node,
    label: str | None = None,
    start: Arrow | None = None,
    end: Arrow | None = None,
    start_label: str | None = None,
    end_label: str | None = None,
    unique: bool = False,
    style: Style | None = None,
) -> list[Link]:
    """Link consecutive nodes together.

    With ``unique=False``, every link receives all the given parameters. With
    ``unique=True``, the nodes form a single flow: ``start`` and ``start_label``
    are only set on the first link, ``end`` and ``end_label`` only on the last
    one, and ``label`` only on the middle link (the first of the two central
    links when their number is even).

    Args:
        *nodes: The nodes to link, in order.
        label: Label of the links.
        start: Decoration of the start of the links.
        end: Decoration of the end of the links.
        start_label: Label near the start of the links.
        end_label: Label near the end of the links.
        unique: Whether the links form a single flow.
        style: Style of the links.

    Returns:
        The created links, in order.
    """
    last = len(nodes) - 2
    middle = last // 2
    return [
        link(
            a,
            b,
            label=label if not unique or i == middle else None,
            start=start if not unique or i == 0 else None,
            end=end if not unique or i == last else None,
            start_label=start_label if not unique or i == 0 else None,
            end_label=end_label if not unique or i == last else None,
            style=style,
        )
        for i, (a, b) in enumerate(pairwise(nodes))
    ]


def save(path: str | Path) -> None:
    """Compute the layout and the routing of the current graph and write it as SVG.

    Args:
        path: Destination file.

    Raises:
        LayoutError: The graph cannot be drawn correctly: two nodes in the same
            cell, lanes out of order, a node drawn inside a frame it does not
            belong to, overlapping frames.
    """
    Path(path).write_text(render(current()), encoding="utf-8")


def main() -> None:
    """Entry point of the ``node-graph`` command."""
    print("node-graph: see README.md")
