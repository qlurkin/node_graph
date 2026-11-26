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

from dataclasses import dataclass, replace
from xml.sax.saxutils import escape

FONT_SIZE = 14
LINE_HEIGHT = 18
CHAR_WIDTH = 8
BOLD_WIDTH = 8.8
CODE_WIDTH = 0.6 * FONT_SIZE  # usual advance of a monospace font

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
        """Estimated width of the run."""
        per_char = CODE_WIDTH if self.code else BOLD_WIDTH if self.bold else CHAR_WIDTH
        return len(self.text) * per_char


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


def text_size(text: str) -> tuple[float, float]:
    """Estimate the size of a formatted, possibly multi-line, text.

    Args:
        text: The text.

    Returns:
        The estimated ``(width, height)``.
    """
    lines = parse(text)
    width = max(sum(span.width for span in line) for line in lines)
    return width, len(lines) * LINE_HEIGHT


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
        attrs.append('font-family="monospace"')
    if not attrs:
        return escape(span.text)
    return f"<tspan {' '.join(attrs)}>{escape(span.text)}</tspan>"


def text_svg(text: str, x: float, y: float, anchor: str = "middle", rotate: bool = False) -> str:
    """Draw a formatted, possibly multi-line, text.

    The block of lines is vertically centered on ``y``.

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
    top = y - (len(lines) - 1) * LINE_HEIGHT / 2
    transform = f' transform="rotate(-90 {x:g} {y:g})"' if rotate else ""
    return "".join(
        f'<text x="{x:g}" y="{top + i * LINE_HEIGHT:g}" text-anchor="{anchor}" '
        f'dominant-baseline="central" font-family="sans-serif" '
        f'font-size="{FONT_SIZE}"{transform}>{"".join(_span_svg(s) for s in line)}</text>'
        for i, line in enumerate(lines)
        if line
    )
