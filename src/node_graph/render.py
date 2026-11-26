"""Rendering of a graph as SVG."""

from __future__ import annotations

import itertools
import warnings
from collections.abc import Sequence
from math import hypot
from pathlib import Path

from .channels import Pairs, clearance_needs
from .core import Graph, Link, Node, Point, Rect, RoutingWarning
from .endlabels import place_end_label
from .frames import Frame
from .labels import extents, xlabel_svg
from .layout import Layout, layout
from .routing import Request, label_position, rounded_path, route_all
from .search import Segment
from .text import text_size, text_svg
from .validate import check_frames, check_graph, describe


def _unit(a: Point, b: Point) -> Point:
    """Unit vector from ``a`` to ``b``."""
    L = hypot(b[0] - a[0], b[1] - a[1]) or 1
    return ((b[0] - a[0]) / L, (b[1] - a[1]) / L)


def _request(link: Link, placed, boxes: dict[Node, Rect]) -> Request:
    """Build the routing request of a link."""
    others = [b for n, b in boxes.items() if n is not link.source and n is not link.target]
    return Request(
        _shape_rect(placed[link.source]),
        _shape_rect(placed[link.target]),
        others,
        link.start_dir,
        link.end_dir,
    )


def _label_svg(text: str, cx: float, cy: float, background: bool = True) -> str:
    """Draw a text centered on a point, optionally over a white background."""
    w, h = text_size(text)
    rect = (
        f'<rect x="{cx - w / 2 - 3:g}" y="{cy - h / 2 - 1:g}" width="{w + 6:g}" '
        f'height="{h + 2:g}" fill="white"/>'
        if background
        else ""
    )
    return rect + text_svg(text, cx, cy)


def _link_svg(
    link: Link,
    pts: list[Point],
    radius: float,
    nodes: Sequence[Rect],
    segments: Sequence[Segment],
) -> tuple[str, list[Point]]:
    """Draw a link: its path, its decorations and its labels.

    Returns:
        The SVG of the link, and the points that the drawing must contain.
    """
    out = [f'<path d="{rounded_path(pts, radius)}" fill="none" stroke="black"/>']
    bounds = list(pts)
    if link.start:
        out.append(link.start(pts[0], _unit(pts[0], pts[1])))
    if link.end:
        out.append(link.end(pts[-1], _unit(pts[-1], pts[-2])))
    if link.label:
        lx, ly = label_position(pts)
        out.append(_label_svg(link.label, lx, ly))
    for text, p, q, decorated in (
        (link.start_label, pts[0], pts[1], link.start is not None),
        (link.end_label, pts[-1], pts[-2], link.end is not None),
    ):
        if text:
            (cx, cy), r = place_end_label(text, p, _unit(p, q), nodes, segments, decorated)
            out.append(_label_svg(text, cx, cy, background=False))
            bounds += [(r[0], r[1]), (r[2], r[3])]
    return "".join(out), bounds


def _shape_rect(placed_node) -> Rect:
    """Rectangle of a placed node, without its external label."""
    x, y, shape = placed_node
    return (x - shape.width / 2, y - shape.height / 2, x + shape.width / 2, y + shape.height / 2)


def _frame_rects(g: Graph, boxes: dict[Node, Rect]) -> dict[Frame, Rect]:
    """Compute the rectangle of each non-empty frame.

    The natural rectangle is the union of the nodes and nested frames, plus the
    padding; each frame can then adjust the rectangles (see ``Frame.adjust``).
    """
    rects: dict[Frame, Rect] = {}

    def rect(f: Frame) -> Rect | None:
        parts = [boxes[n] for n in g.nodes if n.frame is f]
        parts += [r for c in g.frames if c.parent is f if (r := rect(c))]
        if not parts:
            return None
        p = f.padding
        r = (
            min(b[0] for b in parts) - p,
            min(b[1] for b in parts) - (p if f.padding_top is None else f.padding_top),
            max(b[2] for b in parts) + p,
            max(b[3] for b in parts) + p,
        )
        rects[f] = r
        return r

    for f in g.frames:
        rect(f)
    for f in g.frames:
        f.adjust(rects)
    return rects


MAX_RELAYOUTS = 3
RELAXED_CLEAR = 1.0  # clearance of the draft routing (the final routing uses `clear`)


def _boxes(lay: Layout) -> dict[Node, Rect]:
    """Compute the footprint of each node, external label included."""
    boxes: dict[Node, Rect] = {}
    for n, (x, y, s) in lay.placed.items():
        e = extents(n, s)
        boxes[n] = (x - e.left, y - e.top, x + e.right, y + e.bottom)
    return boxes


def _layout_and_route(g: Graph) -> tuple[Layout, dict[Node, Rect], list[list[Point]]]:
    """Compute the layout and the routing, iteratively.

    The links are first routed with a minimal clearance. Wherever they pass close to
    a node, the rows and columns of the grid are moved apart (distances only
    grow). Once the grid is stable, the final routing is computed.
    """
    row_min: Pairs = {}
    col_min: Pairs = {}
    for _ in range(MAX_RELAYOUTS):
        lay = layout(g, row_min, col_min)
        boxes = _boxes(lay)
        draft = route_all(
            [_request(lk, lay.placed, boxes) for lk in g.links],
            g.routing,
            min(RELAXED_CLEAR, g.routing.clear),
        )
        rows, cols = clearance_needs(lay, boxes, draft, g.routing)
        grown_r = {k: v for k, v in rows.items() if v > row_min.get(k, 0) + 1e-6}
        grown_c = {k: v for k, v in cols.items() if v > col_min.get(k, 0) + 1e-6}
        if not grown_r and not grown_c:
            break
        row_min = {**row_min, **grown_r}
        col_min = {**col_min, **grown_c}
    lay = layout(g, row_min, col_min)
    boxes = _boxes(lay)
    fallbacks: set[int] = set()
    paths = route_all(
        [_request(lk, lay.placed, boxes) for lk in g.links], g.routing, None, fallbacks
    )
    for i in sorted(fallbacks):
        lk = g.links[i]
        warnings.warn(
            f"no route around the nodes was found for the link from {describe(lk.source)} "
            f"to {describe(lk.target)}: it is drawn through them",
            RoutingWarning,
            skip_file_prefixes=(str(Path(__file__).parent),),
        )
    return lay, boxes, paths


def render(g: Graph) -> str:
    """Render a graph as an SVG document.

    Args:
        g: The graph.

    Returns:
        The SVG, as a string.

    Raises:
        LayoutError: The graph cannot be drawn correctly, see
            :mod:`node_graph.validate`.
    """
    check_graph(g)
    lay, boxes, paths = _layout_and_route(g)
    placed = lay.placed
    segments = [seg for pts in paths for seg in itertools.pairwise(pts)]
    links = [
        _link_svg(lk, pts, g.routing.radius, list(boxes.values()), segments)
        for lk, pts in zip(g.links, paths, strict=True)
    ]
    rects = _frame_rects(g, boxes)
    check_frames(g, boxes, rects)
    drawings = {
        f: f.decoration(f.label, r[0], r[1], r[2] - r[0], r[3] - r[1])
        for f in g.frames
        if (r := rects.get(f))
    }
    xs = [v for b in boxes.values() for v in (b[0], b[2])]
    ys = [v for b in boxes.values() for v in (b[1], b[3])]
    # the drawing of a frame can extend beyond its rectangle (band, label)
    xs += [v for f, r in rects.items() for v in (r[0] - drawings[f].left, r[2])]
    ys += [v for f, r in rects.items() for v in (r[1] - drawings[f].top, r[3])]
    for _, pts in links:
        xs += [p[0] for p in pts]
        ys += [p[1] for p in pts]
    x0, y0 = min(xs, default=0) - g.margin, min(ys, default=0) - g.margin
    w, h = max(xs, default=0) + g.margin - x0, max(ys, default=0) + g.margin - y0
    frames = "".join(d.svg for d in drawings.values())
    body = "".join(s.draw(x, y) + xlabel_svg(n, s, x, y) for n, (x, y, s) in placed.items())
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" '
        f'viewBox="{x0:g} {y0:g} {w:g} {h:g}">'
        + frames
        + "".join(svg for svg, _ in links)
        + body
        + "</svg>\n"
    )
