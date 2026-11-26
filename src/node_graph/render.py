"""Rendering of a graph as SVG."""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from math import hypot
from pathlib import Path

from .channels import (
    LabelRoom,
    Pairs,
    Pushable,
    Stretch,
    clearance_needs,
    label_needs,
    node_pushables,
    stretch_needs,
)
from .core import FrameDrawing, Graph, Link, Node, Point, Rect, Routing, RoutingWarning
from .frames import Frame
from .labels import extents, node_rects, shape_rect, xlabel_rect, xlabel_svg
from .layout import Layout, layout
from .linklabels import ARROW, VISIBLE, LabelSpec, PlacedLabel, end_rooms, shortage
from .routing import Request, rounded_path, route_all
from .search import Segment
from .style import drawing, element, resolve
from .text import text_svg
from .validate import ancestors, check_frames, check_graph, describe


def _unit(a: Point, b: Point) -> Point:
    """Unit vector from ``a`` to ``b``."""
    L = hypot(b[0] - a[0], b[1] - a[1]) or 1
    return ((b[0] - a[0]) / L, (b[1] - a[1]) / L)


def _label_specs(link: Link) -> list[LabelSpec]:
    """The labels of a link, to place once it is routed."""
    specs = []
    if link.label:
        specs.append(LabelSpec("label", link.label))
    if link.start_label:
        specs.append(LabelSpec("start", link.start_label))
    if link.end_label:
        specs.append(LabelSpec("end", link.end_label))
    return specs


def _request(link: Link, lay: Layout) -> Request:
    """Build the routing request of a link.

    The other nodes and their external labels are obstacles, and so are the
    external labels of the two nodes of the link: it cannot leave or enter a node
    on the side of its external label, unless that side is imposed.
    """
    ends = (link.source, link.target)
    others = [
        r for n, (x, y, s) in lay.placed.items() if n not in ends for r in node_rects(n, s, x, y)
    ]
    for n in set(ends):
        x, y, s = lay.placed[n]
        if (xr := xlabel_rect(n, s, x, y)) is not None:
            others.append(xr)
    (sx, sy, ss), (tx, ty, ts) = lay.placed[link.source], lay.placed[link.target]
    return Request(
        shape_rect(ss, sx, sy),
        shape_rect(ts, tx, ty),
        others,
        link.start_dir,
        link.end_dir,
        _label_specs(link),
        (link.start is not None, link.end is not None),
        link.source.xpos if link.source.xlabel is not None else None,
        link.target.xpos if link.target.xlabel is not None else None,
    )


def _all_node_rects(lay: Layout) -> list[Rect]:
    """Rectangles of all the nodes and of their external labels."""
    return [r for n, (x, y, s) in lay.placed.items() for r in node_rects(n, s, x, y)]


def _label_svg(label: PlacedLabel) -> str:
    """Draw a label of a link; a middle label hides the line under it."""
    r = label.rect
    background = (
        f'<rect x="{r[0]:g}" y="{r[1]:g}" width="{r[2] - r[0]:g}" height="{r[3] - r[1]:g}" '
        f'fill="{resolve().fill}"/>'
        if label.kind == "label"
        else ""
    )
    return background + text_svg(label.text, *label.center)


def _link_svg(link: Link, pts: list[Point], labels: list[PlacedLabel], radius: float) -> str:
    """Draw a link: its path, its decorations and its labels, in the style of the link."""
    out = [f'<path d="{rounded_path(pts, radius)}" fill="none" {resolve().stroke_attrs()}/>']
    if link.start:
        out.append(link.start(pts[0], _unit(pts[0], pts[1])))
    if link.end:
        out.append(link.end(pts[-1], _unit(pts[-1], pts[-2])))
    out += [_label_svg(lb) for lb in labels]
    return "".join(out)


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


@dataclass
class FrameObstacles:
    """What the frames draw that the labels of the links must avoid.

    Attributes:
        reserved: Areas reserved by the frames: their labels, bands, ...
        borders: Sides of their rectangles, band included.
        sides: The sides of their rectangles, with the row or the column of the
            grid each one moves with, for the layout to push them away from the
            labels.
    """

    reserved: list[Rect]
    borders: list[Segment]
    sides: list[Pushable]


def _frame_obstacles(g: Graph, boxes: dict[Node, Rect]) -> FrameObstacles:
    """Compute what the frames draw that the labels of the links must avoid."""
    reserved: list[Rect] = []
    borders: set[Segment] = set()
    sides: list[Pushable] = []
    for f, r in _frame_rects(g, boxes).items():
        d = f.decoration(f.label, r[0], r[1], r[2] - r[0], r[3] - r[1])
        reserved += d.reserved
        outer = (r[0] - d.left, r[1], r[2], r[3])
        for x0, y0, x1, y1 in {r, outer}:
            corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            borders.update(zip(corners, corners[1:] + corners[:1], strict=True))
        inside = [n for n in g.nodes if f in ancestors(n.frame)]
        rows, cols = [n.row for n in inside], [n.col for n in inside]
        x0, y0, x1, y1 = outer
        sides += [
            ((x0, y0, x1, y0), min(rows), None),
            ((x0, y1, x1, y1), max(rows), None),
            ((x0, y0, x0, y1), None, min(cols)),
            ((x1, y0, x1, y1), None, max(cols)),
        ]
    return FrameObstacles(reserved, sorted(borders), sides)


MAX_RELAYOUTS = 3
RELAXED_CLEAR = 1.0  # clearance of the draft routing (the final routing uses `clear`)


def _boxes(lay: Layout) -> dict[Node, Rect]:
    """Compute the footprint of each node, external label included."""
    boxes: dict[Node, Rect] = {}
    for n, (x, y, s) in lay.placed.items():
        e = extents(n, s)
        boxes[n] = (x - e.left, y - e.top, x + e.right, y + e.bottom)
    return boxes


@dataclass
class Drawing:
    """Layout and routing of a graph.

    Attributes:
        layout: Position of the nodes and of the grid.
        boxes: Footprint of each node, external label included.
        paths: Points of the path of each link, in the order of the links.
        labels: Placed labels of each link, in the order of the links.
    """

    layout: Layout
    boxes: dict[Node, Rect]
    paths: list[list[Point]]
    labels: list[list[PlacedLabel]]


def _label_rooms(
    paths: list[list[Point]], labels: list[list[PlacedLabel]], cfg: Routing
) -> list[LabelRoom]:
    """The labels of the links, with the room to keep around them.

    Along its segment, a middle label keeps room for some visible line and for an
    end decoration; elsewhere, the labels keep the clearance of the links.
    """
    rooms: list[LabelRoom] = []
    for pts, placed in zip(paths, labels, strict=True):
        for lb in placed:
            mx = my = cfg.clear
            if lb.host is not None:
                (_, ay), (_, by) = pts[lb.host], pts[lb.host + 1]
                along = max(cfg.clear, VISIBLE + ARROW)
                mx, my = (along, cfg.clear) if ay == by else (cfg.clear, along)
            rooms.append((lb.rect, mx, my))
    return rooms


def _stretches(
    g: Graph, paths: list[list[Point]], labels: list[list[PlacedLabel]]
) -> list[Stretch]:
    """The segments too short for their middle label, with the length they need."""
    out: list[Stretch] = []
    for lk, pts, placed in zip(g.links, paths, labels, strict=True):
        rooms = end_rooms(pts, placed, lk.start is not None, lk.end is not None)
        for lb in placed:
            if lb.host is None:
                continue
            missing = shortage(pts, lb, rooms)
            if missing > 0:
                a, b = pts[lb.host], pts[lb.host + 1]
                out.append((a, b, abs(b[0] - a[0]) + abs(b[1] - a[1]) + missing))
    return out


def _grow(needs: Pairs, current: Pairs) -> Pairs:
    """The needs that exceed the current minimum distances."""
    return {k: v for k, v in needs.items() if v > current.get(k, 0) + 1e-6}


def _layout_and_route(g: Graph) -> Drawing:
    """Compute the layout and the routing, iteratively.

    The links are first routed with a minimal clearance, and their labels placed.
    Wherever links, labels or frames come close to a node, labels to the sides of
    a frame, or a frame needs more room (see :meth:`Frame.room`), the rows and
    columns of the grid are moved apart
    (distances only grow). Once the grid is stable, the final routing is computed.
    The texts are measured in the font size of the graph.
    """
    with drawing(g.style, g.font_size):
        return _iterate(g)


def _iterate(g: Graph) -> Drawing:
    """Body of :func:`_layout_and_route`."""
    row_min: Pairs = {}
    col_min: Pairs = {}
    for _ in range(MAX_RELAYOUTS):
        lay = layout(g, row_min, col_min)
        boxes = _boxes(lay)
        frames = _frame_obstacles(g, boxes)
        draft = route_all(
            [_request(lk, lay) for lk in g.links],
            g.routing,
            [*_all_node_rects(lay), *frames.reserved],
            min(RELAXED_CLEAR, g.routing.clear),
            frames.borders,
        )
        rows, cols = clearance_needs(lay, boxes, draft.paths, g.routing)
        label_rows, label_cols = label_needs(
            lay,
            [*node_pushables(boxes), *frames.sides],
            _label_rooms(draft.paths, draft.labels, g.routing),
        )
        stretch_rows, stretch_cols = stretch_needs(lay, _stretches(g, draft.paths, draft.labels))
        extras = [(label_rows, label_cols), (stretch_rows, stretch_cols)]
        frame_rects = _frame_rects(g, boxes)
        extras += [f.room(g, frame_rects, lay, boxes) for f in g.frames if f in frame_rects]
        for extra_rows, extra_cols in extras:
            for needs, extra in ((rows, extra_rows), (cols, extra_cols)):
                for k, v in extra.items():
                    needs[k] = max(needs.get(k, 0.0), v)
        grown_r, grown_c = _grow(rows, row_min), _grow(cols, col_min)
        if not grown_r and not grown_c:
            break
        row_min = {**row_min, **grown_r}
        col_min = {**col_min, **grown_c}
    lay = layout(g, row_min, col_min)
    boxes = _boxes(lay)
    frames = _frame_obstacles(g, boxes)
    routed = route_all(
        [_request(lk, lay) for lk in g.links],
        g.routing,
        [*_all_node_rects(lay), *frames.reserved],
        borders=frames.borders,
    )
    for i in sorted(routed.fallbacks):
        lk = g.links[i]
        warnings.warn(
            f"no route around the nodes was found for the link from {describe(lk.source)} "
            f"to {describe(lk.target)}: it is drawn through them",
            RoutingWarning,
            skip_file_prefixes=(str(Path(__file__).parent),),
        )
    return Drawing(lay, boxes, routed.paths, routed.labels)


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
    with drawing(g.style, g.font_size):
        return _render(g)


def _render(g: Graph) -> str:
    """Body of :func:`render`."""
    result = _iterate(g)
    boxes = result.boxes
    placed = result.layout.placed
    # each element is drawn in its style
    links = []
    for lk, pts, labels in zip(g.links, result.paths, result.labels, strict=True):
        with element(lk.style):
            links.append(_link_svg(lk, pts, labels, g.routing.radius))
    rects = _frame_rects(g, boxes)
    check_frames(g, boxes, rects)
    drawings: dict[Frame, FrameDrawing] = {}
    for f in g.frames:
        if r := rects.get(f):
            with element(f.style):
                drawings[f] = f.decoration(f.label, r[0], r[1], r[2] - r[0], r[3] - r[1])
    xs = [v for b in boxes.values() for v in (b[0], b[2])]
    ys = [v for b in boxes.values() for v in (b[1], b[3])]
    # the drawing of a frame can extend beyond its rectangle (band, label)
    xs += [v for f, r in rects.items() for v in (r[0] - drawings[f].left, r[2])]
    ys += [v for f, r in rects.items() for v in (r[1] - drawings[f].top, r[3])]
    for pts, labels in zip(result.paths, result.labels, strict=True):
        xs += [p[0] for p in pts] + [v for lb in labels for v in (lb.rect[0], lb.rect[2])]
        ys += [p[1] for p in pts] + [v for lb in labels for v in (lb.rect[1], lb.rect[3])]
    x0, y0 = min(xs, default=0) - g.margin, min(ys, default=0) - g.margin
    w, h = max(xs, default=0) + g.margin - x0, max(ys, default=0) + g.margin - y0
    frames = "".join(d.svg for d in drawings.values())
    nodes = []
    for n, (x, y, s) in placed.items():
        with element(n.style):
            nodes.append(s.draw(x, y) + xlabel_svg(n, s, x, y))
    body = "".join(nodes)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" '
        f'viewBox="{x0:g} {y0:g} {w:g} {h:g}">' + frames + "".join(links) + body + "</svg>\n"
    )
