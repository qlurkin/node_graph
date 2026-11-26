"""Pools and lanes of BPMN diagrams, as composite frames."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import partial
from itertools import pairwise

from ..channels import Pairs
from ..core import FrameDrawing, Graph, LayoutError, Node, Rect
from ..frames import Frame, text_label
from ..layout import Layout
from ..style import Style, resolve
from ..text import text_size
from ..validate import ancestors, describe, frame_name

BAND = 28  # minimum width of the band that holds the label
BAND_MARGIN = 5  # margin between the lines of a label and the sides of its band
LABEL_MARGIN = 10  # margin between the ends of a label and the ends of its band
LANE_PADDING = 20
POOL_FILL = "#d9d9d9"
LANE_FILL = "#efefef"


def band_width(label: str | None) -> float:
    """Width of the band of a pool or of a lane: its label is written across it."""
    if not label:
        return BAND
    return max(BAND, text_size(label)[1] + 2 * BAND_MARGIN)


def label_length(label: str | None) -> float:
    """Height that a pool or a lane needs for its label, written along its band."""
    if not label:
        return 0
    return text_size(label)[0] + 2 * LABEL_MARGIN


def _banded_rect(
    label: str | None, x: float, y: float, w: float, h: float, fill: str, band: float
) -> FrameDrawing:
    """Draw a rectangle with a vertical band on its left, inside of it, that holds the label.

    The fill of the style of the frame is the color of the band, ``fill`` by default.
    """
    s = resolve(Style(fill=fill))
    svg = (
        f'<rect x="{x:g}" y="{y:g}" width="{band:g}" height="{h:g}" {s.shape_attrs()}/>'
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" '
        f"{replace(s, fill='none').shape_attrs()}/>"
    )
    if label:
        svg += text_label(label, x + band / 2, y + h / 2, "middle", rotate=True)
    return FrameDrawing(svg, reserved=((x, y, x + band, y + h),))


def _pool_decoration(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Frame decoration of a pool."""
    return _banded_rect(label, x, y, w, h, POOL_FILL, band_width(label))


def _lane_decoration(
    label: str | None, x: float, y: float, w: float, h: float, band: float = BAND
) -> FrameDrawing:
    """Frame decoration of a lane; the lanes of a pool share the width of their bands."""
    return _banded_rect(label, x, y, w, h, LANE_FILL, band)


@dataclass(eq=False)
class Lane(Frame):
    """A lane of a pool. Create it with :meth:`Pool.lane`."""

    def room(
        self, g: Graph, rects: dict[Frame, Rect], lay: Layout, boxes: dict[Node, Rect]
    ) -> tuple[Pairs, Pairs]:
        """The room of a lane is managed by its pool (see :meth:`Pool.room`)."""
        return {}, {}


@dataclass(eq=False)
class Pool(Frame):
    """A pool: a frame that contains lanes stacked vertically.

    The lanes share the whole width of the pool and touch each other: the boundary
    between two lanes is in the middle of the space that separates their contents.
    A lane without nodes is not drawn.

    Attributes:
        lanes: The lanes of the pool, in order.
    """

    lanes: list[Lane] = field(default_factory=list)
    # Missing height between consecutive lanes, found by adjust(): (rows of the lane
    # above, rows of the lane below, missing height).
    _shortfalls: list[tuple[int, int, float]] = field(default_factory=list, repr=False)

    def lane(self, label: str | None = None, style: Style | None = None) -> Lane:
        """Create a lane of the pool.

        The lane must be used as a context manager inside the ``with`` block of the
        pool: the nodes created in it belong to the lane.

        Args:
            label: Name of the lane.
            style: Style of the lane; its ``fill`` is the color of its band.

        Returns:
            The new lane.
        """
        lane = Lane(label=label, decoration=_lane_decoration, padding=LANE_PADDING, style=style)
        self.lanes.append(lane)
        return lane

    def check(self, g: Graph) -> None:
        """Check that the lanes can be stacked.

        The lanes are stacked in the order they are declared, so the rows of a lane
        must all be below those of the previous lane. When the pool has lanes, every
        node of the pool must be in one of them.

        Args:
            g: The graph.

        Raises:
            LayoutError: The lanes share rows or are not in their declaration
                order, or a node is in the pool but in none of its lanes.
        """
        if not self.lanes:
            return
        for n in g.nodes:
            if n.frame is self:
                raise LayoutError(
                    f"{describe(n)} is in {frame_name(self)} but in none of its lanes"
                )
        bands = []
        for lane in self.lanes:
            rows = [n.row for n in g.nodes if lane in ancestors(n.frame)]
            if rows:
                bands.append((lane, min(rows), max(rows)))
        for (a, a_min, a_max), (b, b_min, b_max) in pairwise(bands):
            if b_min <= a_max:
                raise LayoutError(
                    f"{frame_name(b)} (rows {b_min} to {b_max}) must be entirely below "
                    f"{frame_name(a)} (rows {a_min} to {a_max}): the lanes of a pool are "
                    "stacked in the order they are declared and cannot share rows"
                )

    def adjust(self, rects: dict[Frame, Rect]) -> None:
        """Make the lanes as wide as the pool and stack them without gaps.

        Each lane, and the pool, is made tall enough for its label, by growing it
        evenly above and below its contents. Between two lanes, that room comes
        from the space that separates their contents: when it is not enough, the
        missing height is recorded for :meth:`room`, which asks the layout for it.

        Args:
            rects: Rectangle of each non-empty frame. Modified in place.
        """
        self._shortfalls = []
        if self not in rects:
            return
        pool_band = band_width(self.label)
        lanes = [lane for lane in self.lanes if lane in rects]
        if not lanes:
            x0, y0, x1, y1 = rects[self]
            extra = max(0.0, label_length(self.label) - (y1 - y0)) / 2
            rects[self] = (x0 - pool_band, y0 - extra, x1, y1 + extra)
            return
        lane_band = max(band_width(lane.label) for lane in lanes)
        for lane in lanes:
            lane.decoration = partial(_lane_decoration, band=lane_band)
        x0 = min(rects[lane][0] for lane in lanes) - lane_band
        x1 = max(rects[lane][2] for lane in lanes)
        tops = [rects[lane][1] for lane in lanes]
        bottoms = [rects[lane][3] for lane in lanes]
        # room each lane needs above and below its contents for its label
        extra = [
            max(0.0, label_length(lane.label) - (b - t)) / 2
            for lane, t, b in zip(lanes, tops, bottoms, strict=True)
        ]
        edges = [tops[0] - extra[0]]
        for k in range(len(lanes) - 1):
            # the boundary goes in the middle of what the two lanes leave free
            lo, hi = bottoms[k] + extra[k], tops[k + 1] - extra[k + 1]
            edges.append((lo + hi) / 2)
            # the paddings of two lanes may overlap; not when a label needs the room
            if lo > hi and (extra[k] > 0 or extra[k + 1] > 0):
                self._shortfalls.append((k, k + 1, lo - hi))
        edges.append(bottoms[-1] + extra[-1])
        # the pool label: grow the first and the last lanes outward
        grow = max(0.0, label_length(self.label) - (edges[-1] - edges[0])) / 2
        edges[0] -= grow
        edges[-1] += grow
        for lane, (top, bottom) in zip(lanes, pairwise(edges), strict=True):
            rects[lane] = (x0, top, x1, bottom)
        rects[self] = (x0 - pool_band, edges[0], x1, edges[-1])

    def room(
        self, g: Graph, rects: dict[Frame, Rect], lay: Layout, boxes: dict[Node, Rect]
    ) -> tuple[Pairs, Pairs]:
        """Ask for the room the lane labels need between the lanes.

        Also keeps the nodes outside the pool away from it, like any frame.
        """
        rows, cols = super().room(g, rects, lay, boxes)
        lanes = [lane for lane in self.lanes if lane in rects]
        for k, k1, missing in self._shortfalls:
            last = max(n.row for n in g.nodes if lanes[k] in ancestors(n.frame))
            first = min(n.row for n in g.nodes if lanes[k1] in ancestors(n.frame))
            dist = lay.rows[first] - lay.rows[last] + missing
            rows[(last, first)] = max(rows.get((last, first), 0.0), dist)
        return rows, cols


def pool(label: str | None = None, style: Style | None = None) -> Pool:
    """Create a pool, to be used as a context manager.

    Example::

        with pool("Name") as p:
            with p.lane("Lane 1"):
                a = task("A")

    Args:
        label: Name of the pool.
        style: Style of the pool; its ``fill`` is the color of its band.

    Returns:
        The new pool.
    """
    return Pool(label=label, decoration=_pool_decoration, padding=0, style=style)
