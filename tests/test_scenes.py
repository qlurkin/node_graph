"""Regression tests on complete diagrams: geometric invariants and SVG snapshots.

When a change of the output is intended, review the new SVGs and accept them with::

    uv run pytest --update-snapshots
"""

from __future__ import annotations

import itertools
from pathlib import Path

import pytest

from node_graph.bpmn.pool import Lane, Pool, band_width
from node_graph.core import Graph, Rect
from node_graph.labels import node_rects, shape_rect, xlabel_rect
from node_graph.linklabels import end_rooms, hits, shortage
from node_graph.render import _frame_rects, _layout_and_route, render
from node_graph.routing import segments
from node_graph.search import Segment
from node_graph.style import drawing as style_of
from node_graph.text import text_size
from node_graph.validate import ancestors

from .scenes import SCENES

SNAPSHOTS = Path(__file__).parent / "snapshots"
EPS = 1e-2


def _overlap(a: Rect, b: Rect) -> bool:
    """Whether the interiors of two rectangles overlap."""
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


@pytest.fixture(params=list(SCENES))
def scene(request: pytest.FixtureRequest) -> tuple[str, Graph]:
    """Each reference diagram, freshly built."""
    return request.param, SCENES[request.param]()


def test_nodes_do_not_overlap(scene: tuple[str, Graph]) -> None:
    _, g = scene
    boxes = _layout_and_route(g).boxes
    for (a, ra), (b, rb) in itertools.combinations(boxes.items(), 2):
        assert not _overlap(ra, rb), f"{a.content!r} overlaps {b.content!r}"


def test_links_are_orthogonal(scene: tuple[str, Graph]) -> None:
    _, g = scene
    paths = _layout_and_route(g).paths
    for pts in paths:
        for (x0, y0), (x1, y1) in segments(pts):
            assert x0 == x1 or y0 == y1, f"diagonal segment in {pts}"


def test_links_do_not_cross_nodes(scene: tuple[str, Graph]) -> None:
    _, g = scene
    drawing = _layout_and_route(g)
    lay, paths = drawing.layout, drawing.paths
    for lk, pts in zip(g.links, paths, strict=True):
        for placed in lay.placed.values():
            r = shape_rect(placed[2], placed[0], placed[1])
            for (x0, y0), (x1, y1) in segments(pts):
                seg = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
                # a segment is a degenerate rectangle: test against the open node (path
                # points are rounded to 1e-3, node sides are not)
                hit = (
                    seg[0] < r[2] - EPS
                    and seg[2] > r[0] + EPS
                    and seg[1] < r[3] - EPS
                    and seg[3] > r[1] + EPS
                )
                assert not hit, f"link {lk.source.content!r}->{lk.target.content!r} crosses a node"


def _touch(a: Segment, b: Segment) -> bool:
    """Whether two orthogonal segments share at least one point (ends included)."""
    (ax0, ay0), (ax1, ay1) = a
    (bx0, by0), (bx1, by1) = b
    return (
        min(ax0, ax1) <= max(bx0, bx1) + EPS
        and min(bx0, bx1) <= max(ax0, ax1) + EPS
        and min(ay0, ay1) <= max(by0, by1) + EPS
        and min(by0, by1) <= max(ay0, ay1) + EPS
    )


def test_links_do_not_meet(scene: tuple[str, Graph]) -> None:
    # Independent of the router's own conflict counting, which has had blind spots:
    # two links of these diagrams never share a single point.
    _, g = scene
    paths = _layout_and_route(g).paths
    for (i, p), (j, q) in itertools.combinations(enumerate(paths), 2):
        for a in segments(p):
            for b in segments(q):
                li, lj = g.links[i], g.links[j]
                assert not _touch(a, b), (
                    f"links {li.source.content!r}->{li.target.content!r} and "
                    f"{lj.source.content!r}->{lj.target.content!r} meet near {a[0]}"
                )


def _labels(g: Graph):
    """Each placed label with the index of its link, and the drawing."""
    drawing = _layout_and_route(g)
    placed = [(i, lb) for i, ls in enumerate(drawing.labels) for lb in ls]
    return drawing, placed


def _node_rects(drawing) -> list[tuple[str, Rect]]:
    return [
        (n.content or n.xlabel or "?", r)
        for n, (x, y, s) in drawing.layout.placed.items()
        for r in node_rects(n, s, x, y)
    ]


def test_labels_do_not_cover_nodes(scene: tuple[str, Graph]) -> None:
    _, g = scene
    drawing, placed = _labels(g)
    for i, lb in placed:
        for name, r in _node_rects(drawing):
            assert not _overlap(lb.rect, r), f"{lb.kind} {lb.text!r} of link {i} covers {name!r}"


def test_labels_do_not_overlap(scene: tuple[str, Graph]) -> None:
    _, g = scene
    _, placed = _labels(g)
    for (i, a), (j, b) in itertools.combinations(placed, 2):
        assert not _overlap(a.rect, b.rect), f"{a.text!r} (link {i}) overlaps {b.text!r} (link {j})"


def test_links_do_not_cross_labels(scene: tuple[str, Graph]) -> None:
    _, g = scene
    drawing, placed = _labels(g)
    for i, lb in placed:
        for j, pts in enumerate(drawing.paths):
            for k, seg in enumerate(segments(pts)):
                if j == i and k == lb.host:
                    continue  # a middle label sits on its segment, hiding it
                assert not hits(seg, lb.rect), f"link {j} crosses {lb.text!r} of link {i}"


def test_middle_labels_fit_their_segment(scene: tuple[str, Graph]) -> None:
    _, g = scene
    drawing, _ = _labels(g)
    for lk, pts, ls in zip(g.links, drawing.paths, drawing.labels, strict=True):
        rooms = end_rooms(pts, ls, lk.start is not None, lk.end is not None)
        for lb in ls:
            if lb.host is not None:
                assert shortage(pts, lb, rooms) == 0, f"{lb.text!r} is longer than its segment"


def test_links_avoid_their_own_xlabels(scene: tuple[str, Graph]) -> None:
    _, g = scene
    drawing = _layout_and_route(g)
    for lk, pts in zip(g.links, drawing.paths, strict=True):
        for n in {lk.source, lk.target}:
            x, y, s = drawing.layout.placed[n]
            if (xr := xlabel_rect(n, s, x, y)) is not None:
                assert not any(hits(seg, xr) for seg in segments(pts)), (
                    f"a link of {n.xlabel!r} crosses it"
                )


def _frames(g: Graph):
    drawing = _layout_and_route(g)
    return drawing, _frame_rects(g, drawing.boxes)


def test_pool_and_lane_labels_fit(scene: tuple[str, Graph]) -> None:
    _, g = scene
    _, rects = _frames(g)
    for f, (x0, y0, x1, y1) in rects.items():
        if isinstance(f, (Pool, Lane)) and f.label:
            length, thickness = text_size(f.label)
            assert length <= y1 - y0, f"{f.label!r} is longer than its band"
            band = band_width(f.label)
            assert thickness <= band <= x1 - x0, f"{f.label!r} is wider than its band"


def test_nodes_keep_clear_of_foreign_frames(scene: tuple[str, Graph]) -> None:
    _, g = scene
    drawing, rects = _frames(g)
    clear = g.routing.clear
    for f, r in rects.items():
        d = f.decoration(f.label, r[0], r[1], r[2] - r[0], r[3] - r[1])
        outer = (r[0] - d.left - clear, r[1] - d.top - clear, r[2] + clear, r[3] + clear)
        for n, box in drawing.boxes.items():
            if f not in ancestors(n.frame):
                assert not _overlap(box, outer), f"{n.content!r} is too close to {f.label!r}"


def test_labels_avoid_frames(scene: tuple[str, Graph]) -> None:
    _, g = scene
    drawing, placed = _labels(g)
    with style_of(g.style, g.font_size):
        frames = [
            (f, r, f.decoration(f.label, r[0], r[1], r[2] - r[0], r[3] - r[1]))
            for f, r in _frame_rects(g, drawing.boxes).items()
        ]
    for i, lb in placed:
        for f, r, d in frames:
            for x0, y0, x1, y1 in (r, (r[0] - d.left, r[1], r[2], r[3])):
                sides = [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))]
                sides += [((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]
                assert not any(hits(side, lb.rect) for side in sides), (
                    f"{lb.text!r} of link {i} is on a side of {f.label!r}"
                )
            for area in d.reserved:
                assert not _overlap(lb.rect, area), f"{lb.text!r} covers the label of {f.label!r}"


def test_snapshot(scene: tuple[str, Graph], update_snapshots: bool) -> None:
    name, g = scene
    svg = render(g)
    path = SNAPSHOTS / f"{name}.svg"
    if update_snapshots or not path.exists():
        path.parent.mkdir(exist_ok=True)
        path.write_text(svg, encoding="utf-8")
        if not update_snapshots:
            pytest.skip(f"snapshot created: {path.name}")
        return
    assert svg == path.read_text(encoding="utf-8"), (
        f"{name}.svg changed: check the output, then run `uv run pytest --update-snapshots`"
    )


def test_rendering_is_deterministic() -> None:
    assert render(SCENES["bubble_sort"]()) == render(SCENES["bubble_sort"]())
