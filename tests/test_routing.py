"""Tests of the routing primitives."""

from __future__ import annotations

import pytest

from node_graph.core import Direction, Routing
from node_graph.routing import _simplify, conflicts, min_cost, segments
from node_graph.search import MIN_TURNS, corners, find_path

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


N, E, S, W = range(4)  # indices in DIRS


@pytest.mark.parametrize(
    ("d", "final", "sx", "sy", "expected"),
    [
        (E, E, 1, 0, 0),  # straight ahead
        (E, E, 1, 1, 2),  # ahead and aside: a jog
        (E, S, 1, 1, 1),  # one turn
        (E, E, -1, 0, 4),  # behind, same final direction: loop around
        (E, W, 0, 0, 2),  # U-turn on the spot
        (E, N, 1, 0, 1),  # at the goal level, arrive from the side
    ],
)
def test_min_turns(d: int, final: int, sx: int, sy: int, expected: int) -> None:
    assert MIN_TURNS[d][final][sx + 1][sy + 1] == expected


def test_min_cost_is_a_lower_bound() -> None:
    cfg = Routing()
    # aligned, facing each other: the straight line
    assert min_cost((0, 0), Direction.EAST, (100, 0), Direction.WEST, cfg) == 100
    # target above and to the right, entering from below: one turn
    assert min_cost((0, 0), Direction.EAST, (100, -50), Direction.SOUTH, cfg) == 150 + cfg.bend
    # every route found costs at least the bound
    for d0, d1 in [(Direction.EAST, Direction.WEST), (Direction.NORTH, Direction.SOUTH)]:
        for p1 in [(100.0, 0.0), (100.0, -60.0), (-80.0, 40.0)]:
            found = find_path((0.0, 0.0), d0, p1, d1, [], [], [], cfg, 8)
            assert found is not None
            assert found[1] >= min_cost((0.0, 0.0), d0, p1, d1, cfg) - 1e-9


def test_search_bound() -> None:
    args = ((-50.0, 0.0), Direction.EAST, (50.0, 0.0), Direction.WEST, [], [], [], Routing(), 8)
    found = find_path(*args)
    assert found is not None
    assert find_path(*args, bound=found[1]) is not None  # reachable: kept
    assert find_path(*args, bound=found[1] - 1) is None  # nothing cheaper exists


def test_fallback_warns(monkeypatch: pytest.MonkeyPatch) -> None:
    from node_graph import RoutingWarning, graph, link, node, search
    from node_graph.core import current
    from node_graph.render import render

    monkeypatch.setattr(search, "MAX_EXPANSIONS", 0)  # every search gives up
    graph()
    a = node("A")
    link(a, node("B").right_of(a))
    with pytest.warns(RoutingWarning, match="link from node 'A' .* to node 'B' .* drawn through"):
        render(current())
