from __future__ import annotations

from math import hypot
from xml.sax.saxutils import escape

from .core import Graph, Link, Node
from .decorations import FONT_SIZE, text_size
from .frames import Frame
from .labels import extents, xlabel_svg
from .layout import layout
from .routing import anchor_point, auto_dirs, label_position, rounded_path, route

MARGIN = 20


def _unit(a, b):
    L = hypot(b[0] - a[0], b[1] - a[1]) or 1
    return ((b[0] - a[0]) / L, (b[1] - a[1]) / L)


def _link_svg(link: Link, placed) -> tuple[str, list]:
    cs, ct = placed[link.source], placed[link.target]
    auto_s, auto_t = auto_dirs(cs[:2], ct[:2])
    ds, dt = link.start_dir or auto_s, link.end_dir or auto_t
    p0 = anchor_point(cs[:2], (cs[2].width, cs[2].height), ds)
    p1 = anchor_point(ct[:2], (ct[2].width, ct[2].height), dt)
    pts = route(p0, ds, p1, dt)
    out = [f'<path d="{rounded_path(pts)}" fill="none" stroke="black"/>']
    if link.start:
        out.append(link.start(pts[0], _unit(pts[0], pts[1])))
    if link.end:
        out.append(link.end(pts[-1], _unit(pts[-1], pts[-2])))
    if link.label:
        lx, ly = label_position(pts)
        w, h = text_size(link.label)
        out.append(
            f'<rect x="{lx - w / 2 - 3:g}" y="{ly - h / 2 - 1:g}" width="{w + 6:g}" '
            f'height="{h + 2:g}" fill="white"/>'
            f'<text x="{lx:g}" y="{ly:g}" text-anchor="middle" dominant-baseline="central" '
            f'font-family="sans-serif" font-size="{FONT_SIZE}">{escape(link.label)}</text>'
        )
    return "".join(out), pts


Rect = tuple[float, float, float, float]  # x0, y0, x1, y1


def _frame_rects(g: Graph, boxes: dict[Node, Rect]) -> dict[Frame, Rect]:
    """Rectangle de chaque cadre: union des nœuds et sous-cadres, plus le padding."""
    rects: dict[Frame, Rect] = {}

    def rect(f: Frame) -> Rect | None:
        parts = [boxes[n] for n in g.nodes if n.frame is f]
        parts += [r for c in g.frames if c.parent is f if (r := rect(c))]
        if not parts:
            return None
        p = f.padding
        r = (
            min(b[0] for b in parts) - p,
            min(b[1] for b in parts) - (p if f.padding_top is None else f.padding_top),
            max(b[2] for b in parts) + p,
            max(b[3] for b in parts) + p,
        )
        rects[f] = r
        return r

    for f in g.frames:
        rect(f)
    return rects


def render(g: Graph) -> str:
    placed = layout(g)
    links = [_link_svg(lk, placed) for lk in g.links]
    ext = {n: extents(n, s) for n, (_, _, s) in placed.items()}
    boxes = {
        n: (x - ext[n].left, y - ext[n].top, x + ext[n].right, y + ext[n].bottom)
        for n, (x, y, _) in placed.items()
    }
    rects = _frame_rects(g, boxes)
    drawings = {
        f: f.decoration(f.label, r[0], r[1], r[2] - r[0], r[3] - r[1])
        for f in g.frames
        if (r := rects.get(f))
    }
    xs = [v for b in boxes.values() for v in (b[0], b[2])]
    ys = [v for b in boxes.values() for v in (b[1], b[3])]
    # le dessin d'un cadre peut déborder hors de son rectangle (bandeau, label)
    xs += [v for f, r in rects.items() for v in (r[0] - drawings[f].left, r[2])]
    ys += [v for f, r in rects.items() for v in (r[1] - drawings[f].top, r[3])]
    for _, pts in links:
        xs += [p[0] for p in pts]
        ys += [p[1] for p in pts]
    x0, y0 = min(xs, default=0) - MARGIN, min(ys, default=0) - MARGIN
    w, h = max(xs, default=0) + MARGIN - x0, max(ys, default=0) + MARGIN - y0
    frames = "".join(d.svg for d in drawings.values())
    body = "".join(s.draw(x, y) + xlabel_svg(n, s, x, y) for n, (x, y, s) in placed.items())
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" '
        f'viewBox="{x0:g} {y0:g} {w:g} {h:g}">'
        + frames
        + "".join(svg for svg, _ in links)
        + body
        + "</svg>\n"
    )
