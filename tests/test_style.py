"""Tests of the styles: inheritance, drawing, font size."""

from __future__ import annotations

import re

import pytest

from node_graph import Frame, Style, graph, link, node
from node_graph.arrows import arrow
from node_graph.bpmn import end, message, start, task
from node_graph.core import current
from node_graph.decorations import box
from node_graph.render import _layout_and_route, render
from node_graph.style import DEFAULT, drawing, element, font_size, resolve
from node_graph.text import line_height, text_size, text_svg


def test_over_takes_missing_fields_from_base() -> None:
    s = Style(stroke="red").over(Style(stroke="blue", fill="green"))
    assert s == Style(stroke="red", fill="green")


def test_resolve_order() -> None:
    """Graph, then defaults of the kind of element, then the element."""
    with drawing(Style(stroke="red", fill="yellow", text="gray"), 14):
        assert resolve() == Style("red", "yellow", 1, None, "gray")
        assert resolve(Style(fill="blue")).fill == "blue"
        with element(Style(fill="green")):
            assert resolve(Style(fill="blue")).fill == "green"
            assert resolve(Style(fill="blue")).stroke == "red"
    assert resolve() == DEFAULT


def test_attributes() -> None:
    assert DEFAULT.stroke_attrs() == 'stroke="black"'  # a plain line adds nothing
    s = Style("red", "none", 2.5, "6 4")
    assert s.shape_attrs() == 'fill="none" stroke="red" stroke-width="2.5" stroke-dasharray="6 4"'


def test_text_color_only_when_not_black() -> None:
    assert "fill=" not in text_svg("a", 0, 0)
    with element(Style(text="#123456")):
        assert 'fill="#123456"' in text_svg("a", 0, 0)


def test_font_size_scales_measures_and_layout() -> None:
    small = text_size("Some text\non two lines")
    with drawing(Style(), 28):
        assert font_size() == 28
        assert text_size("Some text\non two lines") == pytest.approx((2 * small[0], 2 * small[1]))
        assert line_height() == 36
        assert 'font-size="28"' in text_svg("a", 0, 0)
    graph(font_size=28)
    node("Some text", box)
    drawn = _layout_and_route(current())
    ((_, _, shape),) = drawn.layout.placed.values()
    # measured at 28 instead of 14, plus the padding of the box
    assert shape.width == pytest.approx(text_size("Some text")[0] * 2 + 20)
    assert 'font-size="28"' in render(current())


def _attrs(svg: str, tag: str) -> list[str]:
    return re.findall(rf"<{tag} [^>]*>", svg)


def test_graph_style_applies_everywhere() -> None:
    graph(style=Style(stroke="navy", fill="ivory", text="maroon"))
    a = node("A", box)
    with Frame("F"):
        b = node("B", box).right_of(a)
    link(a, b, end=arrow, label="l")
    svg = render(current())
    assert 'stroke="black"' not in svg
    assert 'fill="white"' not in svg
    assert re.search(r'<path [^>]*stroke="navy"', svg)
    assert re.search(r'<polygon [^>]*fill="navy"', svg)  # the arrowhead
    assert all('fill="maroon"' in t for t in _attrs(svg, "text"))


def test_element_styles_do_not_leak() -> None:
    graph()
    a = node("A", box, style=Style(fill="pink", text="red"))
    b = node("B", box).right_of(a)
    link(a, b, style=Style(stroke="green", dash="3 3"))
    link(b, node("C", box).right_of(b))
    svg = render(current())
    rects = _attrs(svg, "rect")
    assert sum('fill="pink"' in r for r in rects) == 1
    texts = _attrs(svg, "text")
    assert sum('fill="red"' in t for t in texts) == 1
    paths = _attrs(svg, "path")
    assert ['stroke="green" stroke-dasharray="3 3"' in p for p in paths] == [True, False]


def test_bpmn_colors_are_kept_over_the_graph_style_but_not_the_node_style() -> None:
    graph(style=Style(fill="ivory"))
    s = start()
    end(style=Style(fill="pink")).right_of(s)
    svg = render(current())
    circles = _attrs(svg, "circle")
    assert 'fill="#a5d6a7"' in circles[0]
    assert 'fill="pink"' in circles[1] and 'stroke="#c62828"' in circles[1]


def test_message_flow() -> None:
    graph()
    a = task("A")
    b = task("B").right_of(a)
    message(a, b, style=Style(stroke="blue"))
    svg = render(current())
    (path,) = [p for p in _attrs(svg, "path") if "stroke-dasharray" in p]
    assert 'stroke="blue"' in path and 'stroke-dasharray="6 4"' in path
    (circle,) = _attrs(svg, "circle")
    (head,) = _attrs(svg, "polygon")
    for end_svg in (circle, head):  # hollow, outlined in blue, not dashed
        assert 'fill="white"' in end_svg and 'stroke="blue"' in end_svg
        assert "dasharray" not in end_svg


def test_frame_fill() -> None:
    graph()
    with Frame("F", style=Style(fill="#eef")):
        node("A", box)
    svg = render(current())
    assert 'fill="#eef"' in _attrs(svg, "rect")[0]
