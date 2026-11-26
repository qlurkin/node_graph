r"""Rich text: parsing of a small Markdown subset, size estimation and SVG drawing.

Every text of a diagram (node contents, external labels, link labels, frame labels)
accepts the following inline formatting:

- ``**bold**``
- ``*italic*``
- ``__underline__``
- ```code``` (monospace, its content is not interpreted)

Markers can be combined (``***bold italic***``) and can span several lines. A
marker only opens when followed by a non-space character and only closes when
preceded by one, so ``2 * 3 * 4`` stays as is. A marker without a matching closing
marker is kept as plain text. A backslash escapes a marker character:
``\*`` gives a literal ``*``. Lines are separated by ``"\n"``.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, replace
from functools import cache
from xml.sax.saxutils import escape

from .style import DEFAULT, FONT_SIZE, font_size, resolve

LINE_HEIGHT = 18  # for a font of FONT_SIZE; it scales with the font size
# The widths below are those of these fonts, which are metric-compatible: the text
# is measured as it is drawn on macOS (Helvetica), Windows (Arial) and Linux
# (Liberation Sans).
FONT_FAMILY = "Helvetica, Arial, 'Liberation Sans', sans-serif"
MONO_FAMILY = "Menlo, 'DejaVu Sans Mono', Consolas, monospace"
MONO_WIDTH = 602  # advance of every character of Menlo and DejaVu Sans Mono
WIDE_WIDTH = 1000  # East Asian wide characters, emoji

# Advance widths, in thousandths of an em, of Arial / Helvetica (metric-compatible
# with Liberation Sans), regular and bold, for the characters of _CHARS: ASCII,
# Latin-1, the French ligatures and common punctuation. Generated from the font
# files; italic has the same widths as regular.
# fmt: off
_CHARS = "".join(map(chr, [
    *range(0x20, 0x7F),  # ASCII
    *range(0xA0, 0x100),  # Latin-1
    0x152, 0x153,  # OE, oe ligatures
    0x2013, 0x2014,  # en dash, em dash
    0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E,  # typographic quotes
    0x2020, 0x2021, 0x2022, 0x2026, 0x2030,  # daggers, bullet, ellipsis, per mille
    0x2039, 0x203A, 0x20AC, 0x2122, 0x2212,  # angle quotes, euro, TM, minus
]))
_REGULAR = (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
    1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
    333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
    556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584, 278,
    333, 556, 556, 556, 556, 260, 556, 333, 737, 370, 556, 584, 333, 737, 552, 400,
    549, 333, 333, 333, 576, 537, 333, 333, 333, 365, 556, 834, 834, 834, 611, 667,
    667, 667, 667, 667, 667, 1000, 722, 667, 667, 667, 667, 278, 278, 278, 278, 722,
    722, 778, 778, 778, 778, 778, 584, 778, 722, 722, 722, 722, 667, 667, 611, 556,
    556, 556, 556, 556, 556, 889, 500, 556, 556, 556, 556, 278, 278, 278, 278, 556,
    556, 556, 556, 556, 556, 556, 549, 611, 556, 556, 556, 556, 500, 556, 500, 1000,
    944, 556, 1000, 222, 222, 222, 333, 333, 333, 556, 556, 350, 1000, 1000, 333, 333,
    556, 1000, 584,
)
_BOLD = (
    278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
    975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
    333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
    611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584, 278,
    333, 556, 556, 556, 556, 280, 556, 333, 737, 370, 556, 584, 333, 737, 552, 400,
    549, 333, 333, 333, 576, 556, 333, 333, 333, 365, 556, 834, 834, 834, 611, 722,
    722, 722, 722, 722, 722, 1000, 722, 667, 667, 667, 667, 278, 278, 278, 278, 722,
    722, 778, 778, 778, 778, 778, 584, 778, 722, 722, 722, 722, 667, 667, 611, 556,
    556, 556, 556, 556, 556, 889, 556, 556, 556, 556, 556, 278, 278, 278, 278, 611,
    611, 611, 611, 611, 611, 611, 549, 611, 611, 611, 611, 611, 556, 611, 556, 1000,
    944, 556, 1000, 278, 278, 278, 500, 500, 500, 556, 556, 350, 1000, 1000, 333, 333,
    556, 1000, 584,
)
# fmt: on
_WIDTHS = dict(zip(_CHARS, zip(_REGULAR, _BOLD, strict=True), strict=True))


@cache
def char_width(ch: str, bold: bool = False, code: bool = False) -> int:
    """Estimate the advance width of a character, in thousandths of an em.

    Characters missing from the table are measured as their base character
    (``ŝ`` as ``s``); combining marks and other zero-width characters take no room,
    East Asian wide characters and emoji take a full em (two cells in code).

    Args:
        ch: The character.
        bold: Whether it is bold.
        code: Whether it is in a code span (monospace).

    Returns:
        The estimated width.
    """
    if unicodedata.combining(ch) or unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    wide = unicodedata.east_asian_width(ch) in ("W", "F")
    if code:
        return 2 * MONO_WIDTH if wide else MONO_WIDTH
    if wide:
        return WIDE_WIDTH
    widths = _WIDTHS.get(ch)
    if widths is None:
        base = unicodedata.normalize("NFD", ch)[0]
        widths = _WIDTHS.get(base) or _WIDTHS.get(" " if ch.isspace() else "n")
        assert widths is not None
    return widths[bold]


ESCAPABLE = "\\*_`"
MARKS = (("**", "bold"), ("__", "underline"), ("*", "italic"))


@dataclass(frozen=True)
class Span:
    """A run of text with a uniform style."""

    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False
    code: bool = False

    @property
    def width(self) -> float:
        """Estimated width of the run, in the font size of the graph being drawn."""
        units = sum(char_width(ch, self.bold, self.code) for ch in self.text)
        return units * font_size() / 1000


def _opens(s: str, i: int, mark: str) -> bool:
    """Whether ``mark`` at ``i`` can open a style: followed by a non-space character."""
    j = i + len(mark)
    return j < len(s) and not s[j].isspace()


def _closes(s: str, i: int) -> bool:
    """Whether a marker at ``i`` can close a style: preceded by a non-space character."""
    return i > 0 and not s[i - 1].isspace()


def _has_closer(s: str, i: int, mark: str) -> bool:
    """Whether a closing ``mark`` exists at or after ``i``."""
    k = s.find(mark, i)
    while k != -1:
        if _closes(s, k) and s[k - 1] != "\\":
            return True
        k = s.find(mark, k + 1)
    return False


def _parse_runs(s: str) -> list[Span]:
    """Split a text into styled runs (newlines are kept inside the runs)."""
    runs: list[Span] = []
    style = Span("")
    buf: list[str] = []

    def flush() -> None:
        if buf:
            runs.append(replace(style, text="".join(buf)))
            buf.clear()

    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s) and s[i + 1] in ESCAPABLE:
            buf.append(s[i + 1])
            i += 2
            continue
        if c == "`":
            j = s.find("`", i + 1)
            if j > i + 1:
                flush()
                runs.append(replace(style, text=s[i + 1 : j], code=True))
                i = j + 1
                continue
        for mark, attr in MARKS:
            if not s.startswith(mark, i):
                continue
            active = getattr(style, attr)
            if active and _closes(s, i):
                flush()
                style = replace(style, **{attr: False})
                i += len(mark)
                break
            if not active and _opens(s, i, mark) and _has_closer(s, i + len(mark), mark):
                flush()
                style = replace(style, **{attr: True})
                i += len(mark)
                break
            # a marker that neither opens nor closes is literal text: it must not be
            # split into shorter markers (``**open`` would become an empty italic)
            buf.append(mark)
            i += len(mark)
            break
        else:
            buf.append(c)
            i += 1
    flush()
    return runs


def parse(text: str) -> list[list[Span]]:
    """Parse a formatted text.

    Args:
        text: The text, with Markdown-like inline formatting.

    Returns:
        The lines of the text, each one a list of styled runs.
    """
    lines: list[list[Span]] = [[]]
    for run in _parse_runs(text):
        for k, part in enumerate(run.text.split("\n")):
            if k:
                lines.append([])
            if part:
                lines[-1].append(replace(run, text=part))
    return lines


def line_height() -> float:
    """Distance between two lines of text, in the font size of the graph being drawn."""
    return font_size() * LINE_HEIGHT / FONT_SIZE


def text_size(text: str) -> tuple[float, float]:
    """Estimate the size of a formatted, possibly multi-line, text.

    Args:
        text: The text.

    Returns:
        The estimated ``(width, height)``.
    """
    lines = parse(text)
    width = max(sum(span.width for span in line) for line in lines)
    return width, len(lines) * line_height()


def _span_svg(span: Span) -> str:
    """Draw a styled run as a ``tspan`` (or as bare text when unstyled)."""
    attrs = []
    if span.bold:
        attrs.append('font-weight="bold"')
    if span.italic:
        attrs.append('font-style="italic"')
    if span.underline:
        attrs.append('text-decoration="underline"')
    if span.code:
        attrs.append(f'font-family="{MONO_FAMILY}"')
    if not attrs:
        return escape(span.text)
    return f"<tspan {' '.join(attrs)}>{escape(span.text)}</tspan>"


def text_svg(text: str, x: float, y: float, anchor: str = "middle", rotate: bool = False) -> str:
    """Draw a formatted, possibly multi-line, text.

    The block of lines is vertically centered on ``y``. The text is drawn in the
    font size of the graph, and in the text color of the element being drawn (see
    :mod:`node_graph.style`).

    Args:
        text: The text.
        x: X coordinate of the anchor point.
        y: Y coordinate of the vertical center of the text.
        anchor: SVG ``text-anchor`` value: ``"start"``, ``"middle"`` or ``"end"``.
        rotate: Whether to rotate the text by 90 degrees counter-clockwise around
            ``(x, y)``.

    Returns:
        The SVG of the text.
    """
    lines = parse(text)
    step = line_height()
    top = y - (len(lines) - 1) * step / 2
    transform = f' transform="rotate(-90 {x:g} {y:g})"' if rotate else ""
    color = resolve().text
    fill = f' fill="{color}"' if color != DEFAULT.text else ""
    attrs = (
        f'text-anchor="{anchor}" dominant-baseline="central" font-family="{FONT_FAMILY}" '
        f'font-size="{font_size():g}"{fill} xml:space="preserve"{transform}'
    )
    return "".join(
        f'<text x="{x:g}" y="{top + i * step:g}" {attrs}>'
        f"{''.join(_span_svg(s) for s in line)}</text>"
        for i, line in enumerate(lines)
        if line
    )
