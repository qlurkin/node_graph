"""Placement of the labels of the links: middle label, start and end labels.

A label is placed once its link is routed, among candidate positions, so as to
avoid nodes, other labels and links. The placed labels are then obstacles for the
links routed after (see :func:`node_graph.routing.route_all`), and the layout makes
room for them (see :func:`node_graph.channels.label_needs`).
"""

from __future__ import annotations

import itertools
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from .core import Point, Rect
from .text import text_size

Kind = Literal["label", "start", "end"]
Segment = tuple[Point, Point]

PAD = (3, 1)  # (horizontal, vertical) margin around the text, part of the label
ALONG_DECORATED = 12  # distance from the end of the link to an end label, with a decoration
ALONG_PLAIN = 3  # same, without a decoration
ASIDE = 3  # distance between an end label and the line of the link
VISIBLE = 6  # length of line that stays visible on each side of a middle label
ARROW = 12  # length of an end decoration, that a middle label must not cover

# Costs of a position: collisions with nodes and labels are the worst, then a link
# hidden by the label, then a middle label longer than its segment.
NODE_COST = 1000
LABEL_COST = 1000
LINK_COST = 100
SHORT_COST = 50
TIE = 0.001  # tie-breakers: prefer long segments, then centered positions


@dataclass(frozen=True)
class LabelSpec:
    """A label to place on a link.

    Attributes:
        kind: ``"label"`` for the middle label, ``"start"`` or ``"end"`` for the
            labels near the ends.
        text: The text.
    """

    kind: Kind
    text: str

    @property
    def size(self) -> Point:
        """Size of the label, margins included."""
        w, h = text_size(self.text)
        return w + 2 * PAD[0], h + 2 * PAD[1]


@dataclass(frozen=True)
class PlacedLabel:
    """A label placed on its link.

    Attributes:
        kind: See :class:`LabelSpec`.
        text: The text.
        center: Center of the label.
        rect: Rectangle of the label, margins included.
        host: For a middle label, index of the segment of the path it sits on.
    """

    kind: Kind
    text: str
    center: Point
    rect: Rect
    host: int | None = None


def overlaps(a: Rect, b: Rect) -> bool:
    """Whether the interiors of two rectangles overlap."""
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def hits(seg: Segment, r: Rect) -> bool:
    """Whether an orthogonal segment crosses the interior of a rectangle."""
    (x0, y0), (x1, y1) = seg
    return min(x0, x1) < r[2] and max(x0, x1) > r[0] and min(y0, y1) < r[3] and max(y0, y1) > r[1]


def _rect(c: Point, size: Point) -> Rect:
    w, h = size
    return (c[0] - w / 2, c[1] - h / 2, c[0] + w / 2, c[1] + h / 2)


def _collisions(
    r: Rect,
    own: Sequence[Segment],
    nodes: Sequence[Rect],
    segments: Sequence[Segment],
    labels: Sequence[Rect],
) -> float:
    """Cost of the collisions of a label rectangle."""
    return (
        NODE_COST * sum(overlaps(r, n) for n in nodes)
        + LABEL_COST * sum(overlaps(r, lb) for lb in labels)
        + LINK_COST * sum(hits(s, r) for s in [*own, *segments])
    )


def _end_candidates(
    spec: LabelSpec, p: Point, u: Point, decorated: bool
) -> list[tuple[float, Point]]:
    """Positions of an end label near the end ``p``, ``u`` pointing into the link.

    The label is put after the end decoration, if any, on one side of the line or
    the other: above a horizontal segment and to the right of a vertical one first.
    """
    w, h = spec.size
    n = (-u[1], u[0])
    gap = ALONG_DECORATED if decorated else ALONG_PLAIN
    along = abs(u[0]) * w / 2 + abs(u[1]) * h / 2
    aside = abs(n[0]) * w / 2 + abs(n[1]) * h / 2
    horizontal = u[1] == 0
    sides = sorted([n, (-n[0], -n[1])], key=lambda d: d[1] if horizontal else -d[0])
    return [
        (k * TIE, (p[0] + u[0] * (gap + along) + sx * (ASIDE + aside),
                   p[1] + u[1] * (gap + along) + sy * (ASIDE + aside)))
        for k, (sx, sy) in enumerate(sides)
    ]  # fmt: skip


def end_rooms(
    pts: list[Point], placed: Sequence[PlacedLabel], start_decorated: bool, end_decorated: bool
) -> Point:
    """Length kept free by a middle label at the start and at the end of the link.

    Some line stays visible next to the label, and the label covers neither the
    decorations of the ends nor the end labels.

    Args:
        pts: Path of the link.
        placed: The labels of the link already placed (its end labels).
        start_decorated: Whether the start of the link has a decoration.
        end_decorated: Whether the end of the link has a decoration.

    Returns:
        The room to keep from the start and from the end of the path.
    """
    rooms = []
    for kind, p, q, decorated in (
        ("start", pts[0], pts[1], start_decorated),
        ("end", pts[-1], pts[-2], end_decorated),
    ):
        room = VISIBLE + (ARROW if decorated else 0)
        length = abs(q[0] - p[0]) + abs(q[1] - p[1]) or 1.0
        u = ((q[0] - p[0]) / length, (q[1] - p[1]) / length)
        for lb in placed:
            if lb.kind == kind:  # how far the end label goes along the link
                r = lb.rect
                far = max(
                    (x - p[0]) * u[0] + (y - p[1]) * u[1]
                    for x in (r[0], r[2])
                    for y in (r[1], r[3])
                )
                room = max(room, far + VISIBLE)
        rooms.append(room)
    return rooms[0], rooms[1]


def _margins(k: int, count: int, rooms: Point) -> Point:
    """Room kept at both ends of segment ``k`` of ``count`` by a middle label."""
    return rooms[0] if k == 0 else VISIBLE, rooms[1] if k == count - 1 else VISIBLE


def shortage(pts: list[Point], label: PlacedLabel, rooms: Point) -> float:
    """How much the segment of a middle label is too short for it (0 if it fits).

    Args:
        pts: Path of the link.
        label: The placed middle label.
        rooms: Room to keep at the ends of the link, see :func:`end_rooms`.

    Returns:
        The missing length.
    """
    assert label.host is not None
    k = label.host
    (a, b) = pts[k], pts[k + 1]
    r = label.rect
    extent = r[2] - r[0] if a[1] == b[1] else r[3] - r[1]
    lo, hi = _margins(k, len(pts) - 1, rooms)
    return max(0.0, extent + lo + hi - (abs(b[0] - a[0]) + abs(b[1] - a[1])))


def _middle_candidates(
    spec: LabelSpec, pts: list[Point], rooms: Point
) -> list[tuple[float, Point, int]]:
    """Positions of a middle label: on each segment, with a penalty if it does not fit.

    Returns:
        ``(base cost, center, segment index)`` of each candidate.
    """
    w, h = spec.size
    segs = list(itertools.pairwise(pts))
    lengths = [abs(b[0] - a[0]) + abs(b[1] - a[1]) for a, b in segs]
    longest = max(lengths)
    out: list[tuple[float, Point, int]] = []
    for k, ((a, b), length) in enumerate(zip(segs, lengths, strict=True)):
        if length == 0:
            continue
        extent = w if a[1] == b[1] else h
        lo, hi = _margins(k, len(segs), rooms)
        room = length - lo - hi - extent
        base = TIE * (longest - length)
        if room < 0:
            ts, base = [length / 2], base + SHORT_COST
        else:
            first = lo + extent / 2  # the free interval of the center: [first, first + room]
            ts = [first + room / 2, first, first + room]
        for t in ts:
            f = t / length
            c = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            out.append((base + TIE * abs(t - length / 2), c, k))
    return out


def place_labels(
    pts: list[Point],
    specs: Sequence[LabelSpec],
    decorations: tuple[bool, bool],
    nodes: Sequence[Rect],
    segments: Sequence[Segment],
    labels: Sequence[Rect],
) -> list[PlacedLabel]:
    """Place the labels of a link.

    The end labels are placed first, as they have few possible positions, then the
    middle label. Each label avoids the nodes, the other links, the labels already
    placed (those of the other links and those of this link) and this link itself,
    except the segment that a middle label sits on.

    Args:
        pts: Path of the link.
        specs: Labels of the link.
        decorations: Whether the start and the end of the link have a
            decoration (an arrow, for example), which the labels must not cover.
        nodes: Rectangles of the nodes and of their external labels.
        segments: Segments of the other links.
        labels: Rectangles of the labels of the other links.

    Returns:
        The placed labels, in the order of ``specs``.
    """
    own = list(itertools.pairwise(pts))
    taken = list(labels)
    placed: dict[int, PlacedLabel] = {}
    order = sorted(range(len(specs)), key=lambda i: specs[i].kind == "label")
    for i in order:
        spec = specs[i]
        size = spec.size
        if spec.kind == "label":
            rooms = end_rooms(pts, list(placed.values()), *decorations)
            cands = _middle_candidates(spec, pts, rooms)
            options = [
                (base + _collisions(_rect(c, size), own[:k] + own[k + 1 :], nodes, segments, taken),
                 c, k)
                for base, c, k in cands
            ]  # fmt: skip
        else:
            p, q = (pts[0], pts[1]) if spec.kind == "start" else (pts[-1], pts[-2])
            length = abs(q[0] - p[0]) + abs(q[1] - p[1]) or 1.0
            u = ((q[0] - p[0]) / length, (q[1] - p[1]) / length)
            options = [
                (base + _collisions(_rect(c, size), own, nodes, segments, taken), c, None)
                for base, c in _end_candidates(spec, p, u, decorations[spec.kind == "end"])
            ]
        _, center, host = min(options, key=lambda o: o[0])
        rect = _rect(center, size)
        placed[i] = PlacedLabel(spec.kind, spec.text, center, rect, host)
        taken.append(rect)
    return [placed[i] for i in range(len(specs))]


def label_conflicts(
    pts: list[Point],
    placed: Sequence[PlacedLabel],
    nodes: Sequence[Rect],
    segments: Sequence[Segment],
    labels: Sequence[Rect],
) -> int:
    """Count the label collisions of a link.

    They are the collisions of its labels with the nodes, the other labels and the
    other links, and the crossings of its path through the labels of the other
    links.

    Args:
        pts: Path of the link.
        placed: Its placed labels.
        nodes: Rectangles of the nodes and of their external labels.
        segments: Segments of the other links.
        labels: Rectangles of the labels of the other links.

    Returns:
        The number of collisions.
    """
    own = list(itertools.pairwise(pts))
    count = sum(hits(s, r) for s in own for r in labels)
    for lb in placed:
        count += sum(overlaps(lb.rect, n) for n in nodes)
        count += sum(overlaps(lb.rect, r) for r in labels)
        count += sum(hits(s, lb.rect) for s in segments)
    return count
