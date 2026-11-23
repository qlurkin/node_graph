"""Cadres autour de groupes de nœuds (sans influence sur le layout)."""

from __future__ import annotations

from dataclasses import dataclass
from types import TracebackType
from xml.sax.saxutils import escape

from .core import FrameDecoration, FrameDrawing, current
from .decorations import FONT_SIZE, text_size


def _label(text: str, x: float, y: float, anchor: str = "start", rotate: bool = False) -> str:
    transform = f' transform="rotate(-90 {x:g} {y:g})"' if rotate else ""
    return (
        f'<text x="{x:g}" y="{y:g}" text-anchor="{anchor}" dominant-baseline="central" '
        f'font-family="sans-serif" font-size="{FONT_SIZE}"{transform}>{escape(text)}</text>'
    )


def outline(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Rectangle plein, label au-dessus du coin supérieur gauche."""
    svg = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="none" stroke="black"/>'
    return FrameDrawing(svg + (_label(label, x, y - 10) if label else ""), top=20 if label else 0)


def solid(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Rectangle à trait plein, label encadré à l'intérieur, dans le coin supérieur gauche."""
    svg = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="none" stroke="black"/>'
    if not label:
        return FrameDrawing(svg)
    tw, th = text_size(label)
    tab_w, tab_h = tw + 16, th + 8
    tab = (
        f'<rect x="{x:g}" y="{y:g}" width="{tab_w:g}" height="{tab_h:g}" '
        f'fill="white" stroke="black"/>' + _label(label, x + tab_w / 2, y + tab_h / 2, "middle")
    )
    return FrameDrawing(svg + tab)


def dashed(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Rectangle en pointillés, label au-dessus du coin supérieur gauche."""
    svg = (
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="none" '
        f'stroke="gray" stroke-dasharray="6 4"/>'
    )
    return FrameDrawing(svg + (_label(label, x, y - 10) if label else ""), top=20 if label else 0)


def lane(label: str | None, x: float, y: float, w: float, h: float) -> FrameDrawing:
    """Couloir: rectangle avec un bandeau vertical à gauche portant le label."""
    band = 28
    svg = (
        f'<rect x="{x - band:g}" y="{y:g}" width="{band:g}" height="{h:g}" '
        f'fill="#e8e8e8" stroke="black"/>'
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="none" stroke="black"/>'
    )
    return FrameDrawing(
        svg + (_label(label, x - band / 2, y + h / 2, "middle", rotate=True) if label else ""),
        left=band,
    )


@dataclass(eq=False)
class Frame:
    """Cadre, utilisé comme gestionnaire de contexte: les nœuds créés dans le
    bloc `with` en font partie. Les cadres peuvent être imbriqués."""

    label: str | None = None
    decoration: FrameDecoration = outline
    padding: float = 15
    padding_top: float | None = None  # par défaut: padding
    parent: Frame | None = None

    def __enter__(self) -> Frame:
        g = current()
        self.parent = g.frame
        g.frame = self
        g.frames.append(self)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        current().frame = self.parent
