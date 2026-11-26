"""Pools and lanes of BPMN diagrams, as composite frames."""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import pairwise

from ..core import FrameDrawing, Graph, LayoutError, Rect
from ..frames import Frame, text_label
from ..validate import ancestors, describe, frame_name

BAND = 28
LANE_PADDING = 20


def _banded_rect(
    label: str | None, x: float, y: float, w: float, h: float, fill: str
) -> FrameDrawing:
    """Draw a rectangle with a vertical band on its left, inside of it, that holds the label."""
    svg = (
        f'<rect x="{x:g}" y="{y:g}" width="{BAND:g}" height="{h:g}" fill="{fill}" stroke="black"/>'
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="none" stroke="black"/>'
    )
    if label:
        svg += text_label(label, x + BAND / 2, y + h / 2, "middle", rotate=True)
    return FrameDrawing(svg)


def _pool_decoration(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Frame decoration of a pool."""
    return _banded_rect(label, x, y, w, h, "#d9d9d9")


def _lane_decoration(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Frame decoration of a lane."""
    return _banded_rect(label, x, y, w, h, "#efefef")


@dataclass(eq=False)
class Lane(Frame):
    """A lane of a pool. Create it with :meth:`Pool.lane`."""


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

    def lane(self, label: str | None = None) -> Lane:
        """Create a lane of the pool.

        The lane must be used as a context manager inside the ``with`` block of the
        pool: the nodes created in it belong to the lane.

        Args:
            label: Name of the lane.

        Returns:
            The new lane.
        """
        lane = Lane(label=label, decoration=_lane_decoration, padding=LANE_PADDING)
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

        Args:
            rects: Rectangle of each non-empty frame. Modified in place.
        """
        lanes = [lane for lane in self.lanes if lane in rects]
        if self not in rects:
            return
        if not lanes:
            x0, y0, x1, y1 = rects[self]
            rects[self] = (x0 - BAND, y0, x1, y1)
            return
        x0 = min(rects[lane][0] for lane in lanes) - BAND
        x1 = max(rects[lane][2] for lane in lanes)
        tops = [rects[lane][1] for lane in lanes]
        bottoms = [rects[lane][3] for lane in lanes]
        # boundaries: middle between the bottom of a lane and the top of the next one
        cuts = [(b + t) / 2 for b, t in zip(bottoms, tops[1:], strict=False)]
        edges = [tops[0], *cuts, bottoms[-1]]
        for lane, (top, bottom) in zip(lanes, pairwise(edges), strict=True):
            rects[lane] = (x0, top, x1, bottom)
        rects[self] = (x0 - BAND, edges[0], x1, edges[-1])


def pool(label: str | None = None) -> Pool:
    """Create a pool, to be used as a context manager.

    Example::

        with pool("Name") as p:
            with p.lane("Lane 1"):
                a = task("A")

    Args:
        label: Name of the pool.

    Returns:
        The new pool.
    """
    return Pool(label=label, decoration=_pool_decoration, padding=0)
