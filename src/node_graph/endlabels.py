"""Labels placed near the start or the end of a link."""

from __future__ import annotations

from collections.abc import Sequence

from .core import Point, Rect
from .decorations import text_size

ALONG_DECORATED = 12  # distance from the end of the link, along it, with an end decoration
ALONG_PLAIN = 3  # same, without a decoration
ASIDE = 3  # distance between the label and the line of the link
PAD = (3, 1)  # (horizontal, vertical) margin around the text
OVERLAP_NODE = 10  # weight of a collision with a node (with a link: 1)


def _hits(r: Rect, seg: tuple[Point, Point]) -> bool:
    """Whether a horizontal or vertical segment crosses the interior of a rectangle."""
    (x0, y0), (x1, y1) = seg
    lo_x, hi_x, lo_y, hi_y = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    return lo_x < r[2] and hi_x > r[0] and lo_y < r[3] and hi_y > r[1]


def _overlaps(a: Rect, b: Rect) -> bool:
    """Whether two rectangles overlap."""
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def place_end_label(
    text: str,
    p: Point,
    u: Point,
    nodes: Sequence[Rect],
    segments: Sequence[tuple[Point, Point]],
    decorated: bool,
) -> tuple[Point, Rect]:
    """Place a label near the end of a link.

    The label is placed after the end decoration, on one side of the link line. The
    side that collides the least is kept (nodes weigh more than other links). On a
    tie, the label goes above a horizontal segment and to the right of a vertical one.

    Args:
        text: The label.
        p: End of the link.
        u: Unit vector from ``p`` toward the inside of the link.
        nodes: Rectangles of the nodes.
        segments: Segments of all the links.
        decorated: Whether the end of the link has a decoration (an arrow, for
            example). The label is then placed farther, to clear it.

    Returns:
        The center of the label, and its rectangle (margins included).
    """
    w, h = text_size(text)
    w, h = w + 2 * PAD[0], h + 2 * PAD[1]
    n = (-u[1], u[0])
    gap = ALONG_DECORATED if decorated else ALONG_PLAIN
    along = abs(u[0]) * w / 2 + abs(u[1]) * h / 2
    aside = abs(n[0]) * w / 2 + abs(n[1]) * h / 2
    # preferred side first: above a horizontal segment, right of a vertical one
    horizontal = u[1] == 0
    sides = sorted([n, (-n[0], -n[1])], key=lambda d: d[1] if horizontal else -d[0])

    candidates: list[tuple[float, Point, Rect]] = []
    for sx, sy in sides:
        cx = p[0] + u[0] * (gap + along) + sx * (ASIDE + aside)
        cy = p[1] + u[1] * (gap + along) + sy * (ASIDE + aside)
        rect = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        cost = OVERLAP_NODE * sum(_overlaps(rect, r) for r in nodes) + sum(
            _hits(rect, seg) for seg in segments
        )
        candidates.append((cost, (cx, cy), rect))
    _, center, rect = min(candidates, key=lambda c: c[0])
    return center, rect
