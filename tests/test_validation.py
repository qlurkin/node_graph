"""Tests of the checks that reject graphs that would be drawn wrong."""

from __future__ import annotations

import pytest

from node_graph import Frame, LayoutError, graph, node
from node_graph.bpmn import pool, task, xor_gate
from node_graph.core import current
from node_graph.render import render

from .scenes import SCENES


def raises(match: str) -> pytest.RaisesExc:
    return pytest.raises(LayoutError, match=match)


@pytest.mark.parametrize("name", list(SCENES))
def test_reference_scenes_are_valid(name: str) -> None:
    render(SCENES[name]())


def test_same_cell() -> None:
    graph()
    node("A")
    node("B")  # forgot to place it
    with raises(r"node 'B' \(row 0, col 0\) is in the same cell as node 'A'"):
        render(current())


def test_same_cell_after_moves() -> None:
    graph()
    a = node("A")
    node("B").right_of(a)
    node("C").delta(a, dcol=1)
    with raises("node 'C'.* same cell as node 'B'"):
        render(current())


def test_node_without_text_is_described_by_its_cell() -> None:
    graph()
    a = xor_gate()
    xor_gate().right_of(a)
    xor_gate().right_of(a)
    with raises(r"node at \(row 0, col 1\)"):
        render(current())


def test_lane_above_previous_lane() -> None:
    graph()
    with pool("P") as p:
        with p.lane("L1"):
            a = task("A").delta(task("first"), drow=1)
        with p.lane("L2"):
            task("B").delta(a, drow=-1, dcol=1)  # row 0: above A, declared after it
    with raises(r"lane 'L2' \(rows 0 to 0\) must be entirely below lane 'L1' \(rows 0 to 1\)"):
        render(current())


def test_interleaved_lanes() -> None:
    graph()
    with pool("P") as p:
        with p.lane("L1"):
            a = task("A")
            task("A2").below(a, amount=2)
        with p.lane("L2"):
            task("B").delta(a, drow=1, dcol=1)
    with raises("lane 'L2' .* must be entirely below lane 'L1'"):
        render(current())


def test_node_in_pool_outside_lanes() -> None:
    graph()
    with pool("P") as p:
        with p.lane("L1"):
            a = task("A")
        task("Loose").below(a)
    with raises("node 'Loose' .* is in pool 'P' but in none of its lanes"):
        render(current())


def test_pool_without_lanes_is_a_plain_frame() -> None:
    graph()
    with pool("P"):
        a = task("A")
        task("B").right_of(a)
    render(current())


def test_stacked_lanes_with_empty_lane() -> None:
    graph()
    with pool("P") as p:
        with p.lane("L1"):
            a = task("A")
        with p.lane("Empty"):
            pass
        with p.lane("L3"):
            task("C").below(a, amount=3)
    render(current())


def test_nested_frame_inside_lane() -> None:
    graph()
    with pool("P") as p:
        with p.lane("L1"), Frame(label="inner"):
            a = task("A")
        with p.lane("L2"):
            task("B").below(a)
    render(current())


def test_node_inside_foreign_frame() -> None:
    graph()
    with Frame(label="F"):
        a = node("A")
        node("C").delta(a, drow=2, dcol=2)
    node("B").delta(a, drow=1, dcol=1)  # outside the frame, but in its area
    with raises("node 'B' .* does not belong to frame 'F' but would be drawn inside it"):
        render(current())


def test_node_outside_frame_away_from_it() -> None:
    graph()
    with Frame(label="F"):
        a = node("A")
    node("B").right_of(a)
    render(current())


def test_overlapping_frames() -> None:
    # large paddings: the frames overlap between their nodes, without containing them
    graph()
    with Frame(label="F1", padding=60):
        a = node("A")
    with Frame(label="F2", padding=60):
        node("B").right_of(a, amount=3)
    with raises("frame 'F1' and frame 'F2' overlap"):
        render(current())


def test_nested_frames_are_allowed() -> None:
    graph()
    with Frame(label="outer"):
        a = node("A")
        with Frame(label="inner"):
            node("B").right_of(a)
    render(current())


def test_save_raises(tmp_path) -> None:
    from node_graph import save

    graph()
    node("A")
    node("B")
    with raises("same cell"):
        save(tmp_path / "out.svg")
    assert not (tmp_path / "out.svg").exists()


def test_pool_without_lanes_fits_its_label() -> None:
    from node_graph.bpmn.pool import band_width
    from node_graph.render import _frame_rects, _layout_and_route
    from node_graph.text import text_size

    graph()
    name = "a pool\non two lines, longer than its one task"
    with pool(name) as p:
        task("a")
    drawing = _layout_and_route(current())
    _, y0, _, y1 = _frame_rects(current(), drawing.boxes)[p]
    length, thickness = text_size(name)
    assert y1 - y0 >= length
    assert band_width(name) >= thickness
    assert f'width="{band_width(name):g}"' in render(current())
