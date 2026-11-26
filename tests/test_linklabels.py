"""Tests of the placement of the labels of the links, and of the room made for them."""

from __future__ import annotations

import re

from node_graph import Direction, graph, link, node
from node_graph.arrows import arrow
from node_graph.bpmn import task, xor_gate
from node_graph.core import current
from node_graph.decorations import rounded_box
from node_graph.linklabels import ARROW, VISIBLE, LabelSpec, end_rooms, place_labels, shortage
from node_graph.render import _layout_and_route, render

H = [(0.0, 0.0), (200.0, 0.0)]  # a horizontal link


def test_middle_label_centered_on_its_link() -> None:
    (lb,) = place_labels(H, [LabelSpec("label", "abc")], (False, False), [], [], [])
    assert lb.center == (100.0, 0.0)
    assert lb.host == 0
    # with an arrow at the end, centered on what the arrow leaves free
    (lb,) = place_labels(H, [LabelSpec("label", "abc")], (False, True), [], [], [])
    assert lb.center == ((VISIBLE + 200 - VISIBLE - ARROW) / 2, 0.0)


def test_middle_label_avoids_a_node() -> None:
    node_over_center = (80.0, -30.0, 120.0, 30.0)
    (lb,) = place_labels(H, [LabelSpec("label", "abc")], (False, True), [node_over_center], [], [])
    assert lb.center != (100.0, 0.0)
    assert not (lb.rect[0] < 120 and lb.rect[2] > 80)


def test_middle_label_prefers_a_segment_where_it_fits() -> None:
    pts = [(0.0, 0.0), (0.0, 30.0), (300.0, 30.0)]  # short vertical, long horizontal
    (lb,) = place_labels(pts, [LabelSpec("label", "a long label")], (False, True), [], [], [])
    assert lb.host == 1


def test_end_labels_beside_the_ends() -> None:
    specs = [LabelSpec("start", "s"), LabelSpec("end", "e")]
    start, end = place_labels(H, specs, (False, True), [], [], [])
    assert start.rect[2] < 50 and start.rect[3] <= 0  # near the start, above the line
    assert end.rect[0] > 150 and end.rect[3] <= 0
    # the arrow at the end pushes the end label farther from it
    _, plain = place_labels(H, specs, (False, False), [], [], [])
    assert plain.rect[2] > end.rect[2]


def test_end_label_avoids_another_label() -> None:
    above = place_labels(H, [LabelSpec("end", "e")], (False, True), [], [], [])[0].rect
    (lb,) = place_labels(H, [LabelSpec("end", "e")], (False, True), [], [], [above])
    assert lb.rect[1] >= 0  # moved below the line


def test_room_for_end_labels_and_arrows() -> None:
    specs = [LabelSpec("label", "abc"), LabelSpec("end", "an end label")]
    placed = place_labels(H, specs, (False, True), [], [], [])
    start_room, end_room = end_rooms(H, placed, False, True)
    end_label = placed[1]
    assert end_room >= 200 - end_label.rect[0]  # beyond the end label
    assert start_room < end_room
    assert shortage(H, placed[0], (start_room, end_room)) == 0
    assert shortage(H, placed[0], (100.0, 100.0)) > 0


def _graph_with_label(text: str, below: bool) -> None:
    graph()
    a = node("A", rounded_box(4))
    b = node("B", rounded_box(4))
    (b.below if below else b.right_of)(a)
    link(a, b, label=text, end=arrow)


def test_layout_makes_room_for_a_long_label_between_columns() -> None:
    _graph_with_label("a rather long label between two close nodes", below=False)
    drawing = _layout_and_route(current())
    ((lb,),) = drawing.labels
    (x0, _), (x1, _) = drawing.paths[0][0], drawing.paths[0][-1]
    assert x1 - x0 >= lb.rect[2] - lb.rect[0] + 2 * 6 + 12


def test_layout_makes_room_for_a_tall_label_between_rows() -> None:
    _graph_with_label("a\nlabel\non\nfive\nlines", below=True)
    drawing = _layout_and_route(current())
    ((lb,),) = drawing.labels
    (_, y0), (_, y1) = drawing.paths[0][0], drawing.paths[0][-1]
    assert y1 - y0 >= lb.rect[3] - lb.rect[1] + 2 * 6 + 12


def test_links_do_not_leave_through_the_xlabel_side() -> None:
    graph()
    g = xor_gate(xlabel="question ?", xpos=Direction.EAST)
    t = task("next").right_of(g)
    link(g, t)
    drawing = _layout_and_route(current())
    x, y, s = drawing.layout.placed[g]
    assert drawing.paths[0][0] != (x + s.width / 2, y)  # not from the east side


def test_imposed_side_is_kept_even_with_an_xlabel() -> None:
    graph()
    g = xor_gate(xlabel="question ?", xpos=Direction.EAST)
    t = task("next").right_of(g)
    link(g, t, start_dir=Direction.EAST)
    drawing = _layout_and_route(current())
    x, y, s = drawing.layout.placed[g]
    assert drawing.paths[0][0] == (x + s.width / 2, y)


def test_drawing_contains_the_labels() -> None:
    graph()
    a = node("A")
    link(a, node("B").below(a), label="a label much wider than the two nodes")
    svg = render(current())
    m = re.search(r'viewBox="([-\d.]+) [-\d.]+ ([\d.]+)', svg)
    assert m is not None
    drawing = _layout_and_route(current())
    ((lb,),) = drawing.labels
    left, width = float(m[1]), float(m[2])
    assert left <= lb.rect[0] and left + width >= lb.rect[2]
