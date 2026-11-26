"""Tests of the inline formatting of texts."""

from __future__ import annotations

import pytest

from node_graph.text import (
    FONT_SIZE,
    LINE_HEIGHT,
    MONO_FAMILY,
    Span,
    char_width,
    parse,
    text_size,
    text_svg,
)


def styles(text: str) -> list[list[tuple[str, ...]]]:
    """Parse a text into ``(text, *active styles)`` tuples, line by line."""
    names = ("bold", "italic", "underline", "code")
    return [[(s.text, *(k for k in names if getattr(s, k))) for s in line] for line in parse(text)]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("plain", [[("plain",)]]),
        ("**b**", [[("b", "bold")]]),
        ("*i*", [[("i", "italic")]]),
        ("__u__", [[("u", "underline")]]),
        ("`c`", [[("c", "code")]]),
        ("***bi***", [[("bi", "bold", "italic")]]),
        ("a **b** c", [[("a ",), ("b", "bold"), (" c",)]]),
        ("`co*de*`", [[("co*de*", "code")]]),  # code content is not interpreted
        ("**`x`**", [[("x", "bold", "code")]]),
    ],
)
def test_styles(text: str, expected: list[list[tuple[str, ...]]]) -> None:
    assert styles(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "2 * 3 * 4",  # markers followed / preceded by a space
        "**open",  # no closing marker
        "a_b_c",  # single underscores are not a marker
        "C:\\path",  # backslash before a non-marker character
        "``",  # empty code
    ],
)
def test_left_as_is(text: str) -> None:
    assert styles(text) == [[(text,)]]


def test_escapes() -> None:
    assert styles(r"\*a\* \_ \` \\") == [[("*a* _ ` \\",)]]


def test_style_spans_lines() -> None:
    assert styles("**a\nb**") == [[("a", "bold")], [("b", "bold")]]


def test_empty_lines() -> None:
    assert parse("a\n\nb") == [[Span("a")], [], [Span("b")]]


def test_size_ignores_markers() -> None:
    assert text_size("*abc*") == text_size("abc")
    assert text_size("abc")[1] == LINE_HEIGHT


def test_size_of_styles() -> None:
    assert text_size("**abc**")[0] > text_size("abc")[0]
    assert text_size("`abc`")[0] > text_size("abc")[0]
    assert text_size("a\nbcd") == (text_size("bcd")[0], 2 * LINE_HEIGHT)


def test_svg_plain_text_has_no_tspan() -> None:
    assert "<tspan" not in text_svg("plain & simple", 0, 0)
    assert "plain &amp; simple" in text_svg("plain & simple", 0, 0)


def test_svg_styles() -> None:
    svg = text_svg("**b** *i* __u__ `c` <x>", 0, 0)
    assert '<tspan font-weight="bold">b</tspan>' in svg
    assert '<tspan font-style="italic">i</tspan>' in svg
    assert '<tspan text-decoration="underline">u</tspan>' in svg
    assert f'<tspan font-family="{MONO_FAMILY}">c</tspan>' in svg
    assert "&lt;x&gt;" in svg


def test_svg_lines_are_centered() -> None:
    svg = text_svg("a\nb", 10, 100)
    assert f'y="{100 - LINE_HEIGHT / 2:g}"' in svg
    assert f'y="{100 + LINE_HEIGHT / 2:g}"' in svg


def test_svg_rotation() -> None:
    assert 'transform="rotate(-90 5 7)"' in text_svg("a", 5, 7, rotate=True)


def test_char_widths_follow_the_font() -> None:
    # Helvetica / Arial advance widths, in thousandths of an em
    assert char_width("i") == 222
    assert char_width("W") == 944
    assert char_width("m") == 833
    assert char_width("b") == 556
    assert char_width("b", bold=True) == 611
    assert char_width("î") == 278  # not the width of "i"


def test_narrow_and_wide_letters() -> None:
    assert text_size("iiiiiiiiii")[0] < text_size("WWWWWWWWWW")[0] / 3


def test_width_in_pixels() -> None:
    assert text_size("W")[0] == 944 * FONT_SIZE / 1000


def test_missing_characters_use_their_base_letter() -> None:
    assert char_width("ŝ") == char_width("s")
    assert char_width("Ŵ", bold=True) == char_width("W", bold=True)


def test_zero_width_characters() -> None:
    assert char_width("\u0301") == 0  # combining acute accent
    assert char_width("\u200b") == 0  # zero width space
    assert text_size("e\u0301")[0] == text_size("e")[0]


def test_wide_characters() -> None:
    assert char_width("日") == 1000
    assert char_width("😀") == 1000
    assert char_width("日", code=True) == 2 * char_width("a", code=True)


def test_code_is_monospace() -> None:
    assert char_width("i", code=True) == char_width("W", code=True)


def test_spaces_are_preserved() -> None:
    # the width counts every space: the SVG must not collapse them
    assert text_size("a  b")[0] > text_size("a b")[0]
    assert 'xml:space="preserve"' in text_svg("a  b", 0, 0)
