"""Tests of the routing primitives."""

from __future__ import annotations

from node_graph.core import Direction, Routing
from node_graph.routing import _simplify, conflicts, segments
from node_graph.search import corners, find_path

# A link B that turns at (0, 0): it comes from the right and goes down.
B = [(50.0, 0.0), (0.0, 0.0), (0.0, 50.0)]


def test_simplify_merges_straight_lines() -> None:
    assert _simplify([(0, 0), (0, 5), (0, 10), (5, 10)]) == [(0, 0), (0, 10), (5, 10)]


def test_simplify_ignores_float_noise() -> None:
    # 1102.6000000000001 vs 1102.6 once kept a useless vertex mid-line, where other
    # links could cross without the crossing being counted
    pts = [(1102.6000000000001, 85.0), (1102.6, 70.0), (1102.6, 0.0), (952.8, 0.0)]
    assert _simplify(pts) == [(1102.6, 85.0), (1102.6, 0.0), (952.8, 0.0)]


def test_conflicts_crossing() -> None:
    assert conflicts([(-50.0, 25.0), (50.0, 25.0)], segments(B)) == 1


def test_conflicts_overlap() -> None:
    assert conflicts([(10.0, 0.0), (40.0, 0.0)], segments(B)) == 1


def test_conflicts_disjoint() -> None:
    assert conflicts([(-50.0, -10.0), (50.0, -10.0)], segments(B)) == 0


def test_corners() -> None:
    assert corners(segments(B)) == {(0.0, 0.0)}
    assert corners(segments([(0.0, 0.0), (0.0, 10.0), (0.0, 20.0)])) == set()


def test_touching_corners_count_as_a_conflict() -> None:
    # A turns at the same point as B, toward the other side: the links touch
    touching = [(-50.0, 0.0), (0.0, 0.0), (0.0, -50.0)]
    assert conflicts(touching, segments(B)) == 1
    shifted = [(-50.0, 0.0), (-25.0, 0.0), (-25.0, -50.0)]
    assert conflicts(shifted, segments(B)) == 0


def test_search_avoids_touching_corners() -> None:
    found = find_path(
        (-50.0, 0.0),
        Direction.EAST,
        (0.0, -50.0),
        Direction.SOUTH,
        [],
        [],
        segments(B),
        Routing(),
        8,
    )
    assert found is not None
    path, _ = found
    assert (0.0, 0.0) not in path


def test_search_avoids_obstacles() -> None:
    wall = (-10.0, -100.0, 10.0, 100.0)
    found = find_path(
        (-50.0, 0.0),
        Direction.EAST,
        (50.0, 0.0),
        Direction.WEST,
        [wall],
        [wall],
        [],
        Routing(),
        8,
    )
    assert found is not None
    path, _ = found
    for (x0, y0), (x1, y1) in segments(path):
        assert not (
            min(x0, x1) < 10 and max(x0, x1) > -10 and min(y0, y1) < 100 and max(y0, y1) > -100
        ), path
