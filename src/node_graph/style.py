"""Styles: colors, line widths and dashes of the elements of a diagram.

A :class:`Style` can be given to a graph (:func:`node_graph.graph`), a node, a link
or a frame. Its fields left to ``None`` are inherited. The style an element is
drawn with is, from the weakest to the strongest:

1. the style of the graph, over :data:`DEFAULT`;
2. the defaults of the kind of element (the colors of a BPMN event, the gray
   dashes of a :func:`node_graph.frames.dashed` frame, ...);
3. the style of the element itself.

While an element is drawn, :func:`resolve` gives that style: the decorations call
it to draw themselves. A custom decoration can do the same::

    def my_box(content):
        def draw(cx, cy):
            s = resolve(Style(fill="#eef"))  # light blue unless told otherwise
            return f'<rect ... {s.shape_attrs()}/>' + text_svg(content, cx, cy)
        ...

The size of the text, set for the whole graph, is given by :func:`font_size`.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import astuple, dataclass

__all__ = ["DEFAULT", "Style", "font_size", "resolve"]


@dataclass(frozen=True)
class Style:
    """How to draw an element. ``None`` fields are inherited.

    Attributes:
        stroke: Color of the lines (outline of a node or of a frame, line of a link,
            its arrowheads).
        fill: Color of the inside of a node; for a frame, of its inside, or of its
            band for a pool or a lane. ``"none"`` for no fill.
        width: Width of the lines.
        dash: Dashes of the lines, as an SVG ``stroke-dasharray``: ``"6 4"`` for
            dashes of 6 separated by gaps of 4.
        text: Color of the texts of the element.
    """

    stroke: str | None = None
    fill: str | None = None
    width: float | None = None
    dash: str | None = None
    text: str | None = None

    def over(self, base: Style) -> Style:
        """This style, with its ``None`` fields taken from ``base``."""
        return Style(
            *(a if a is not None else b for a, b in zip(astuple(self), astuple(base), strict=True))
        )

    def stroke_attrs(self) -> str:
        """SVG attributes of the lines: stroke, and width and dashes when not plain."""
        out = f'stroke="{self.stroke}"'
        if self.width is not None and self.width != 1:
            out += f' stroke-width="{self.width:g}"'
        if self.dash:
            out += f' stroke-dasharray="{self.dash}"'
        return out

    def shape_attrs(self) -> str:
        """SVG attributes of a closed shape: fill, then the attributes of the lines."""
        return f'fill="{self.fill}" {self.stroke_attrs()}'


DEFAULT = Style(stroke="black", fill="white", width=1, dash=None, text="black")
"""The style of a graph that is not given one."""

FONT_SIZE = 14

_graph: ContextVar[tuple[Style, float]] = ContextVar("graph_style", default=(DEFAULT, FONT_SIZE))
_element: ContextVar[Style | None] = ContextVar("element_style", default=None)


def resolve(defaults: Style | None = None) -> Style:
    """The style of the element being drawn.

    Args:
        defaults: Defaults of the kind of element, between the style of the graph
            and the style of the element.

    Returns:
        The complete style (no ``None`` field, except ``dash``).
    """
    base = _graph.get()[0]
    if defaults is not None:
        base = defaults.over(base)
    own = _element.get()
    return base if own is None else own.over(base)


def font_size() -> float:
    """Size of the font of the graph being drawn."""
    return _graph.get()[1]


@contextmanager
def drawing(style: Style, size: float) -> Generator[None]:
    """Set the style and the font size of the graph being laid out and drawn."""
    token = _graph.set((style.over(DEFAULT), size))
    try:
        yield
    finally:
        _graph.reset(token)


@contextmanager
def element(style: Style | None) -> Generator[None]:
    """Set the style of the element being drawn (``None``: no style of its own)."""
    token = _element.set(style)
    try:
        yield
    finally:
        _element.reset(token)
