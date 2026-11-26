"""Regression tests on complete diagrams: geometric invariants and SVG snapshots.

When a change of the output is intended, review the new SVGs and accept them with::

    uv run pytest --update-snapshots
"""

from __future__ import annotations

import itertools
from pathlib import Path

import pytest

from node_graph.core import Graph, Rect
from node_graph.render import _layout_and_route, _shape_rect, render
from node_graph.routing import segments
from node_graph.search import Segment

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
    _, boxes, _ = _layout_and_route(g)
    for (a, ra), (b, rb) in itertools.combinations(boxes.items(), 2):
        assert not _overlap(ra, rb), f"{a.content!r} overlaps {b.content!r}"


def test_links_are_orthogonal(scene: tuple[str, Graph]) -> None:
    _, g = scene
    _, _, paths = _layout_and_route(g)
    for pts in paths:
        for (x0, y0), (x1, y1) in segments(pts):
            assert x0 == x1 or y0 == y1, f"diagonal segment in {pts}"


def test_links_do_not_cross_nodes(scene: tuple[str, Graph]) -> None:
    _, g = scene
    lay, _, paths = _layout_and_route(g)
    for lk, pts in zip(g.links, paths, strict=True):
        for placed in lay.placed.values():
            r = _shape_rect(placed)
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
    _, _, paths = _layout_and_route(g)
    for (i, p), (j, q) in itertools.combinations(enumerate(paths), 2):
        for a in segments(p):
            for b in segments(q):
                li, lj = g.links[i], g.links[j]
                assert not _touch(a, b), (
                    f"links {li.source.content!r}->{li.target.content!r} and "
                    f"{lj.source.content!r}->{lj.target.content!r} meet near {a[0]}"
                )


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
