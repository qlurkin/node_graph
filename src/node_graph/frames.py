"""Frames drawn around groups of nodes.

Frames do not influence the layout: their rectangle is computed from the nodes
they contain.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import TracebackType
from typing import TYPE_CHECKING, Self

from .core import FrameDecoration, FrameDrawing, Graph, Node, Rect, current
from .style import Style, resolve
from .text import text_size, text_svg

if TYPE_CHECKING:
    from .channels import Pairs
    from .layout import Layout


def text_label(text: str, x: float, y: float, anchor: str = "start", rotate: bool = False) -> str:
    """Draw a formatted text label.

    Args:
        text: The text.
        x: X coordinate of the anchor point.
        y: Y coordinate of the anchor point.
        anchor: SVG ``text-anchor`` value: ``"start"``, ``"middle"`` or ``"end"``.
        rotate: Whether to rotate the text by 90 degrees counter-clockwise around
            the anchor point.

    Returns:
        The SVG of the text.
    """
    return text_svg(text, x, y, anchor, rotate)


def outline(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Frame decoration: plain rectangle, label above the top-left corner.

    Args:
        label: Label of the frame, if any.
        x: X coordinate of the left side of the frame rectangle.
        y: Y coordinate of the top side of the frame rectangle.
        w: Width of the frame rectangle.
        h: Height of the frame rectangle.

    Returns:
        The drawing of the frame.
    """
    attrs = resolve(Style(fill="none")).shape_attrs()
    svg = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" {attrs}/>'
    return _titled(svg, label, x, y)


def _titled(svg: str, label: str | None, x: float, y: float) -> FrameDrawing:
    """Add a label above the top-left corner of a frame."""
    if not label:
        return FrameDrawing(svg)
    tw, th = text_size(label)
    title = (x, y - 10 - th / 2, x + tw, y - 10 + th / 2)
    return FrameDrawing(svg + text_label(label, x, y - 10), top=20, reserved=(title,))


def solid(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Frame decoration: plain rectangle, label in a box inside the top-left corner.

    The box takes room inside the frame; use ``padding_top`` to keep it clear of
    the nodes. It is filled with the fill of the frame, or else of the graph.

    Args:
        label: Label of the frame, if any.
        x: X coordinate of the left side of the frame rectangle.
        y: Y coordinate of the top side of the frame rectangle.
        w: Width of the frame rectangle.
        h: Height of the frame rectangle.

    Returns:
        The drawing of the frame.
    """
    attrs = resolve(Style(fill="none")).shape_attrs()
    svg = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" {attrs}/>'
    if not label:
        return FrameDrawing(svg)
    tw, th = text_size(label)
    tab_w, tab_h = tw + 16, th + 8
    tab = (
        f'<rect x="{x:g}" y="{y:g}" width="{tab_w:g}" height="{tab_h:g}" '
        f"{resolve().shape_attrs()}/>" + text_label(label, x + tab_w / 2, y + tab_h / 2, "middle")
    )
    return FrameDrawing(svg + tab, reserved=((x, y, x + tab_w, y + tab_h),))


def dashed(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Frame decoration: dashed rectangle, label above the top-left corner.

    Args:
        label: Label of the frame, if any.
        x: X coordinate of the left side of the frame rectangle.
        y: Y coordinate of the top side of the frame rectangle.
        w: Width of the frame rectangle.
        h: Height of the frame rectangle.

    Returns:
        The drawing of the frame.
    """
    attrs = resolve(Style(fill="none", stroke="gray", dash="6 4")).shape_attrs()
    svg = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" {attrs}/>'
    return _titled(svg, label, x, y)


def lane(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Frame decoration: rectangle with a vertical band on its left.

    The band is outside of the rectangle and holds the rotated label. The fill of
    the style of the frame is the color of the band.

    Args:
        label: Label of the frame, if any.
        x: X coordinate of the left side of the frame rectangle.
        y: Y coordinate of the top side of the frame rectangle.
        w: Width of the frame rectangle.
        h: Height of the frame rectangle.

    Returns:
        The drawing of the frame.
    """
    band = 28
    s = resolve(Style(fill="#e8e8e8"))
    svg = (
        f'<rect x="{x - band:g}" y="{y:g}" width="{band:g}" height="{h:g}" {s.shape_attrs()}/>'
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" '
        f"{replace(s, fill='none').shape_attrs()}/>"
    )
    return FrameDrawing(
        svg + (text_label(label, x - band / 2, y + h / 2, "middle", rotate=True) if label else ""),
        left=band,
        reserved=((x - band, y, x, y + h),),
    )


@dataclass(eq=False)
class Frame:
    """A frame around a group of nodes, used as a context manager.

    The nodes created inside the ``with`` block belong to the frame. Frames can be
    nested. A frame without nodes is not drawn.

    Example::

        with Frame(label="Title", decoration=solid):
            a = node("A")

    Attributes:
        label: Label of the frame.
        decoration: Function that draws the frame.
        padding: Distance between the nodes and the frame.
        padding_top: Distance on the top side, if different from ``padding``.
        style: Style of the frame, over the style of the graph. Its ``fill`` is the
            color of the inside of the frame (none by default).
        parent: Enclosing frame, set when the block is entered.
    """

    label: str | None = None
    decoration: FrameDecoration = outline
    padding: float = 15
    padding_top: float | None = None
    style: Style | None = None
    parent: Frame | None = None

    def adjust(self, rects: dict[Frame, Rect]) -> None:
        """Hook called by the renderer once the natural rectangles are computed.

        The natural rectangle of a frame is the union of its nodes and nested
        frames, plus the padding. A composite frame can override this method to
        modify the rectangles, its own and those of its nested frames.

        Args:
            rects: Rectangle of each non-empty frame. Modified in place.
        """

    def room(
        self, g: Graph, rects: dict[Frame, Rect], lay: Layout, boxes: dict[Node, Rect]
    ) -> tuple[Pairs, Pairs]:
        """Hook called during the layout: the room the frame needs in the grid.

        By default, the nodes that do not belong to the frame are pushed away from
        it, and from the parts of its drawing outside of its rectangle (a label
        above it, for example), so that they keep the clearance of the links. A
        node above the rows of the frame is pushed up, one below them down, and
        one beside them sideways. A
        composite frame can extend this method to ask for more room.

        Args:
            g: The graph.
            rects: Rectangle of each non-empty frame, adjusted.
            lay: The current layout.
            boxes: Footprint of each node.

        Returns:
            The minimum distances to impose between pairs of rows and between pairs
            of columns.
        """
        from .validate import ancestors

        r = rects.get(self)
        if r is None:
            return {}, {}
        drawing = self.decoration(self.label, r[0], r[1], r[2] - r[0], r[3] - r[1])
        x0, y0, x1, y1 = r[0] - drawing.left, r[1] - drawing.top, r[2], r[3]
        inside = [n for n in g.nodes if self in ancestors(n.frame)]
        top, bottom = min(n.row for n in inside), max(n.row for n in inside)
        left, right = min(n.col for n in inside), max(n.col for n in inside)
        clear = g.routing.clear
        rows: Pairs = {}
        cols: Pairs = {}

        def push(needs: Pairs, grid: dict[int, float], a: int, b: int, missing: float) -> None:
            # moving the rows (or columns) a and b apart leaves the frame as it is
            if missing > 0:
                needs[(a, b)] = max(needs.get((a, b), 0.0), grid[b] - grid[a] + missing)

        for n, (bx0, by0, bx1, by1) in boxes.items():
            if n in inside:
                continue
            if n.row < top:
                push(rows, lay.rows, n.row, top, by1 + clear - y0)
            elif n.row > bottom:
                push(rows, lay.rows, bottom, n.row, y1 + clear - by0)
            elif n.col < left:
                push(cols, lay.cols, n.col, left, bx1 + clear - x0)
            elif n.col > right:
                push(cols, lay.cols, right, n.col, x1 + clear - bx0)
        return rows, cols

    def check(self, g: Graph) -> None:
        """Hook called by the renderer before the layout, to reject invalid contents.

        A composite frame can override this method to enforce rules on the
        placement of its nodes.

        Args:
            g: The graph.

        Raises:
            LayoutError: The contents of the frame cannot be drawn correctly.
        """

    def __enter__(self) -> Self:
        """Open the frame: the nodes created from now on belong to it."""
        g = current()
        self.parent = g.frame
        g.frame = self
        g.frames.append(self)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Close the frame."""
        current().frame = self.parent
