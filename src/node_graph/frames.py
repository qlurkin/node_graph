"""Frames drawn around groups of nodes.

Frames do not influence the layout: their rectangle is computed from the nodes
they contain.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import TracebackType
from typing import Self

from .core import FrameDecoration, FrameDrawing, Graph, Rect, current
from .text import text_size, text_svg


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
    svg = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="none" stroke="black"/>'
    return FrameDrawing(
        svg + (text_label(label, x, y - 10) if label else ""), top=20 if label else 0
    )


def solid(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Frame decoration: plain rectangle, label in a box inside the top-left corner.

    The box takes room inside the frame; use ``padding_top`` to keep it clear of
    the nodes.

    Args:
        label: Label of the frame, if any.
        x: X coordinate of the left side of the frame rectangle.
        y: Y coordinate of the top side of the frame rectangle.
        w: Width of the frame rectangle.
        h: Height of the frame rectangle.

    Returns:
        The drawing of the frame.
    """
    svg = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="none" stroke="black"/>'
    if not label:
        return FrameDrawing(svg)
    tw, th = text_size(label)
    tab_w, tab_h = tw + 16, th + 8
    tab = (
        f'<rect x="{x:g}" y="{y:g}" width="{tab_w:g}" height="{tab_h:g}" '
        f'fill="white" stroke="black"/>' + text_label(label, x + tab_w / 2, y + tab_h / 2, "middle")
    )
    return FrameDrawing(svg + tab)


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
    svg = (
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="none" '
        f'stroke="gray" stroke-dasharray="6 4"/>'
    )
    return FrameDrawing(
        svg + (text_label(label, x, y - 10) if label else ""), top=20 if label else 0
    )


def lane(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Frame decoration: rectangle with a vertical band on its left.

    The band is outside of the rectangle and holds the rotated label.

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
    svg = (
        f'<rect x="{x - band:g}" y="{y:g}" width="{band:g}" height="{h:g}" '
        f'fill="#e8e8e8" stroke="black"/>'
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="none" stroke="black"/>'
    )
    return FrameDrawing(
        svg + (text_label(label, x - band / 2, y + h / 2, "middle", rotate=True) if label else ""),
        left=band,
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
        parent: Enclosing frame, set when the block is entered.
    """

    label: str | None = None
    decoration: FrameDecoration = outline
    padding: float = 15
    padding_top: float | None = None
    parent: Frame | None = None

    def adjust(self, rects: dict[Frame, Rect]) -> None:
        """Hook called by the renderer once the natural rectangles are computed.

        The natural rectangle of a frame is the union of its nodes and nested
        frames, plus the padding. A composite frame can override this method to
        modify the rectangles, its own and those of its nested frames.

        Args:
            rects: Rectangle of each non-empty frame. Modified in place.
        """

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
