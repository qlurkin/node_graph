"""Decorations for nodes: functions that draw a node and compute its size."""

from __future__ import annotations

from xml.sax.saxutils import escape

from .core import Decoration, Shape

FONT_SIZE = 14
LINE_HEIGHT = 18
CHAR_WIDTH = 8
PADDING = 10


def text_size(content: str) -> tuple[float, float]:
    r"""Estimate the size of a (possibly multi-line) text.

    The estimation uses a fixed character width.

    Args:
        content: The text. Lines are separated by ``"\n"``.

    Returns:
        The estimated ``(width, height)``.
    """
    lines = content.split("\n")
    return (max(len(line) for line in lines) * CHAR_WIDTH, len(lines) * LINE_HEIGHT)


def text_svg(content: str, cx: float, cy: float) -> str:
    r"""Draw a (possibly multi-line) text centered on a point.

    Args:
        content: The text. Lines are separated by ``"\n"``.
        cx: X coordinate of the center.
        cy: Y coordinate of the center.

    Returns:
        The SVG of the text.
    """
    lines = content.split("\n")
    top = cy - len(lines) * LINE_HEIGHT / 2 + LINE_HEIGHT / 2
    return "".join(
        f'<text x="{cx:g}" y="{top + i * LINE_HEIGHT:g}" text-anchor="middle" '
        f'dominant-baseline="central" font-family="sans-serif" '
        f'font-size="{FONT_SIZE}">{escape(line)}</text>'
        for i, line in enumerate(lines)
    )


def plain(content: str) -> Shape:
    """Node decoration that draws the text only.

    Args:
        content: Text of the node.

    Returns:
        The shape of the node.
    """
    w, h = text_size(content)
    return Shape(w, h, lambda cx, cy: text_svg(content, cx, cy))


def rounded_box(
    radius: float,
    *,
    top: float = PADDING,
    right: float = PADDING,
    bottom: float = PADDING,
    left: float = PADDING,
) -> Decoration:
    """Create a decoration that draws the text in a rectangle with rounded corners.

    Args:
        radius: Radius of the corners. It is reduced when larger than half the
            width or height of the rectangle.
        top: Padding between the text and the top of the rectangle.
        right: Padding between the text and the right of the rectangle.
        bottom: Padding between the text and the bottom of the rectangle.
        left: Padding between the text and the left of the rectangle.

    Returns:
        A node decoration.
    """

    def decoration(content: str) -> Shape:
        tw, th = text_size(content)
        w, h = tw + left + right, th + top + bottom
        r = min(radius, w / 2, h / 2)
        return Shape(
            w,
            h,
            lambda cx, cy: (
                f'<rect x="{cx - w / 2:g}" y="{cy - h / 2:g}" width="{w:g}" height="{h:g}" '
                f'rx="{r:g}" fill="white" stroke="black"/>'
                + text_svg(content, cx + (left - right) / 2, cy + (top - bottom) / 2)
            ),
        )

    return decoration


box = rounded_box(0)
"""Node decoration that draws the text in a rectangle with square corners."""


def diamond(content: str) -> Shape:
    """Node decoration that draws the text in a diamond.

    Args:
        content: Text of the node.

    Returns:
        The shape of the node.
    """
    tw, th = text_size(content)
    w, h = 2 * (tw + PADDING), 2 * (th + PADDING)

    def draw(cx: float, cy: float) -> str:
        corners = [(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)]
        pts = " ".join(f"{px:g},{py:g}" for px, py in corners)
        return f'<polygon points="{pts}" fill="white" stroke="black"/>' + text_svg(content, cx, cy)

    return Shape(w, h, draw)


def ellipse(content: str) -> Shape:
    """Node decoration that draws the text in an ellipse.

    Args:
        content: Text of the node.

    Returns:
        The shape of the node.
    """
    tw, th = text_size(content)
    w, h = tw * 1.5 + 2 * PADDING, th * 1.5 + 2 * PADDING
    return Shape(
        w,
        h,
        lambda cx, cy: (
            f'<ellipse cx="{cx:g}" cy="{cy:g}" rx="{w / 2:g}" ry="{h / 2:g}" '
            f'fill="white" stroke="black"/>' + text_svg(content, cx, cy)
        ),
    )
