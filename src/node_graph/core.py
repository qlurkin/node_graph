"""Data model of NodeGraph: nodes, links, graph and routing parameters."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

from .style import FONT_SIZE, Style

if TYPE_CHECKING:
    from .frames import Frame

Point = tuple[float, float]
Rect = tuple[float, float, float, float]  # (x0, y0, x1, y1)


class LayoutError(ValueError):
    """The graph cannot be drawn correctly, for example two nodes share a cell."""


class RoutingWarning(UserWarning):
    """A link could not be routed around the nodes, and is drawn through them."""


class Direction(Enum):
    """A side of a node, or a direction of travel (y axis pointing down)."""

    NORTH = (0, -1)
    EAST = (1, 0)
    SOUTH = (0, 1)
    WEST = (-1, 0)

    @property
    def vector(self) -> Point:
        """Unit vector of the direction."""
        return self.value

    @property
    def opposite(self) -> Direction:
        """The opposite direction."""
        return Direction((-self.value[0], -self.value[1]))

    @property
    def horizontal(self) -> bool:
        """Whether the direction is ``EAST`` or ``WEST``."""
        return self.value[1] == 0


@dataclass
class Shape:
    """Result of a node decoration: its size and how to draw it.

    Attributes:
        width: Width of the node.
        height: Height of the node.
        draw: Function that takes the coordinates ``(cx, cy)`` of the center of
            the node and returns its SVG.
    """

    width: float
    height: float
    draw: Callable[[float, float], str]


# A node decoration takes the content of the node and returns its Shape.
Decoration = Callable[[str], Shape]
# A link end decoration takes the tip of the link and the unit vector pointing from
# the tip toward the link, and returns SVG.
Arrow = Callable[[Point, Point], str]


@dataclass
class FrameDrawing:
    """Drawing of a frame.

    Attributes:
        svg: SVG of the frame.
        left: How far the drawing extends beyond the left side of the frame rectangle.
        top: How far the drawing extends beyond the top side of the frame rectangle.
        reserved: Areas of the drawing that the labels of the links must not cover:
            its label, a band or a box that holds it.
    """

    svg: str
    left: float = 0
    top: float = 0
    reserved: tuple[Rect, ...] = ()


# A frame decoration takes (label, x, y, width, height) and returns a FrameDrawing.
FrameDecoration = Callable[[str | None, float, float, float, float], FrameDrawing]


@dataclass(eq=False)
class Node:
    """A node of the graph.

    Attributes:
        content: Text of the node.
        decoration: Function that draws the node and computes its size.
        row: Row index in the grid.
        col: Column index in the grid.
        xlabel: External label.
        xpos: Side of the node on which the external label is drawn.
        xgap: Distance between the node and its external label.
        frame: Innermost frame the node belongs to.
        style: Style of the node, over the style of the graph.
    """

    content: str
    decoration: Decoration
    row: int = 0
    col: int = 0
    xlabel: str | None = None
    xpos: Direction = Direction.NORTH
    xgap: float = 5
    frame: Frame | None = None
    style: Style | None = None

    def delta(self, other: Node, drow: int = 0, dcol: int = 0) -> Node:
        """Place the node relative to another one.

        The position is computed immediately: later moves of ``other`` do not
        move this node.

        Args:
            other: Reference node.
            drow: Number of rows below ``other`` (negative: above).
            dcol: Number of columns to the right of ``other`` (negative: to the left).

        Returns:
            The node itself, to allow chaining.
        """
        self.row, self.col = other.row + drow, other.col + dcol
        return self

    def below(self, other: Node, amount: int = 1) -> Node:
        """Place the node below another one, on the same column.

        Args:
            other: Reference node.
            amount: Number of rows.

        Returns:
            The node itself, to allow chaining.
        """
        return self.delta(other, drow=amount, dcol=0)

    def above(self, other: Node, amount: int = 1) -> Node:
        """Place the node above another one, on the same column.

        Args:
            other: Reference node.
            amount: Number of rows.

        Returns:
            The node itself, to allow chaining.
        """
        return self.delta(other, drow=-amount, dcol=0)

    def right_of(self, other: Node, amount: int = 1) -> Node:
        """Place the node to the right of another one, on the same row.

        Args:
            other: Reference node.
            amount: Number of columns.

        Returns:
            The node itself, to allow chaining.
        """
        return self.delta(other, drow=0, dcol=amount)

    def left_of(self, other: Node, amount: int = 1) -> Node:
        """Place the node to the left of another one, on the same row.

        Args:
            other: Reference node.
            amount: Number of columns.

        Returns:
            The node itself, to allow chaining.
        """
        return self.delta(other, drow=0, dcol=-amount)


@dataclass
class Link:
    """A link between two nodes.

    See :func:`node_graph.link` for the meaning of the attributes.
    """

    source: Node
    target: Node
    label: str | None = None
    start: Arrow | None = None
    end: Arrow | None = None
    start_dir: Direction | None = None
    end_dir: Direction | None = None
    start_label: str | None = None
    end_label: str | None = None
    style: Style | None = None


@dataclass
class Routing:
    """Parameters of the layout and routing of the links.

    See :func:`node_graph.graph` for the meaning of the attributes.
    """

    clear: float = 8
    track: float = 8
    tracks: int = 2
    stub: float = 15
    radius: float = 8
    bend: float = 20
    overlap: float = 5
    cross: float = 100
    side: float = 10


@dataclass
class Graph:
    """A graph: nodes, links, frames and drawing parameters.

    Attributes:
        gapx: Minimum horizontal spacing of the grid.
        gapy: Minimum vertical spacing of the grid.
        margin: Margin around the drawing.
        style: Style of the whole graph, see :mod:`node_graph.style`.
        font_size: Size of the font of all the texts.
        routing: Routing parameters.
        nodes: Nodes, in creation order.
        links: Links, in creation order.
        frames: Frames, outermost first.
        frame: Frame being declared (innermost open ``with`` block), if any.
    """

    gapx: float = 30
    gapy: float = 30
    margin: float = 20
    style: Style = field(default_factory=Style)
    font_size: float = FONT_SIZE
    routing: Routing = field(default_factory=Routing)
    nodes: list[Node] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    frames: list[Frame] = field(default_factory=list)
    frame: Frame | None = None


_current = Graph()


def current() -> Graph:
    """Return the current graph."""
    return _current


def reset(g: Graph) -> Graph:
    """Make ``g`` the current graph and return it."""
    global _current
    _current = g
    return g
