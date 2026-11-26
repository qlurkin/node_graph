"""Reference diagrams used by the tests.

Each scene builds a graph with the public API and returns it. They are copies of
the example scripts, frozen here so that editing the examples does not change the
tests.
"""

from __future__ import annotations

from collections.abc import Callable

from node_graph import Direction, Frame, Style, graph, link, node
from node_graph.arrows import arrow
from node_graph.bpmn import end, flow, message, pool, sequence, start, task, xor_gate
from node_graph.core import Graph, current
from node_graph.decorations import diamond, rounded_box
from node_graph.frames import dashed, solid


def basic() -> Graph:
    """Frame, diamond, external label, forced sides, link labels."""
    graph(gap=100)
    with Frame(label="Titre", decoration=solid, padding_top=40):
        a = node(content="A", decoration=rounded_box(8))
        b = node(content="B", decoration=diamond, xlabel="un label", xpos=Direction.WEST).delta(
            a, drow=1, dcol=1
        )
        c = node(content="C").below(b)
        d = node(content="D").right_of(b)
    link(a, b, start=None, end=arrow, start_dir=Direction.EAST, end_dir=Direction.NORTH)
    link(b, c, label="relation", start=arrow, end=arrow)
    link(b, d, end=arrow)
    return current()


def bpmn_pool() -> Graph:
    """BPMN pool with two lanes."""
    graph()
    with pool("Pool Name") as p:
        with p.lane("Lane 1"):
            s = start()
            a = xor_gate().right_of(s)
            b = task("Action 2").right_of(a)
        with p.lane("Lane 2"):
            c = task("Action 3").below(a)
            d = task("Action 4").right_of(c)
            e = end().right_of(d)
    sequence(s, a, b, d, e)
    sequence(a, c, d)
    return current()


def bubble_sort() -> Graph:
    """BPMN flowchart with loops back, formatted text and end labels.

    The ``x6 -> x1`` link must go around the whole diagram: it once crossed other
    links at points where the crossings were not counted.
    """
    graph()
    s = start()
    x1 = xor_gate().right_of(s)
    t1 = task("Mettre 0\ndans `i`").right_of(x1)
    t2 = task("Mettre 0\ndans `compteur`").right_of(t1)
    x2 = xor_gate().right_of(t2)
    x3 = xor_gate(
        xlabel="L'élément `i` est\nplus grand que celui\nqui le suit ?", xpos=Direction.SOUTH
    ).right_of(x2)
    t3 = task("Échanger\nl'élément `i`\net le suivant").right_of(x3, amount=2)
    t4 = task("Incrémenter\n`compteur` de 1").right_of(t3)
    x4 = xor_gate().right_of(t4)
    x5 = xor_gate(
        xlabel="L'élément `i` est\nle dernier de\nla liste ?", xpos=Direction.SOUTH
    ).right_of(x4)
    x6 = xor_gate(xlabel="`compteur` est\négal à 0").right_of(x5)
    e = end().right_of(x6)
    t5 = task("passer `i` à\nl'élément suivant").above(t4)
    sequence(s, x1, t1, t2, x2, x3)
    flow(x3, t3, start_label="oui")
    sequence(t3, t4, x4, x5)
    flow(x5, x6, start_label="oui")
    flow(x6, e, start_label="oui")
    flow(x3, x4, start_label="non")
    flow(x5, t5, start_label="non")
    flow(t5, x2)
    flow(x6, x1, start_label="non")
    return current()


def formatting() -> Graph:
    """Formatted text everywhere: nodes, external labels, links, frame."""
    graph(gap=40)
    with Frame(label="**Formatted** frame"):
        a = node(
            "**Bold** and *italic*\n__underline__ and `code()`",
            decoration=rounded_box(8),
            xlabel="*xlabel*",
        )
        b = node("plain `x = 1`", decoration=rounded_box(8)).right_of(a)
    link(a, b, label="**label**", end=arrow, end_label="`end`")
    return current()


def labels() -> Graph:
    """Every kind of label in tight spots.

    Long middle labels between close nodes, end labels next to middle labels, an
    external label on the side a link would naturally leave from.
    """
    graph()
    s = start()
    g = xor_gate(xlabel="Commande\nvalide ?", xpos=Direction.EAST).right_of(s)
    t1 = task("Préparer").right_of(g)
    t2 = task("Refuser").below(g)
    t3 = task("Expédier").right_of(t1)
    e = end().right_of(t3)
    sequence(s, g)
    flow(g, t1, start_label="oui", label="**traitement standard**")
    flow(g, t2, start_label="non", label="motif du refus")
    sequence(t1, t3, label="envoi par transporteur")
    flow(t3, e, end_label="fin")
    flow(t2, e, label="notification", end_label="échec")
    return current()


def lanes() -> Graph:
    """A pool and lanes whose names are longer, or have more lines, than they fit.

    With nodes outside the pool, just above and just below it.
    """
    graph()
    above = node("outside, above")
    with pool("A pool name that is longer than the pool itself") as p:
        with p.lane("Service client"):
            s = start().below(above)
            a = task("Recevoir").right_of(s)
        with p.lane("Logistique\net transport"):
            b = task("Préparer").below(a)
        with p.lane("Direction"):
            c = task("Valider").below(b)
            e = end().right_of(c)
    node("outside, below").below(s, amount=3)
    sequence(s, a, b, c, e)
    return current()


def styles() -> Graph:
    """Styles of the graph, of nodes, links and frames, and a larger font."""
    graph(font_size=18, style=Style(stroke="#37474f", text="#263238"))
    a = node("Normal", rounded_box(6))
    error = Style(fill="#ffebee", stroke="#c62828", width=2, text="#b71c1c")
    b = node("**Error**", rounded_box(6), style=error).right_of(a)
    with Frame("Group", style=Style(fill="#e3f2fd")):
        c = node("Inside", rounded_box(6)).below(a)
    with Frame("Dashed", decoration=dashed):
        d = node("Other", rounded_box(6)).below(b)
    link(a, b, end=arrow, label="fails", style=Style(stroke="#c62828", width=2, text="#c62828"))
    link(a, c, end=arrow, style=Style(dash="2 3"))
    link(c, d, end=arrow, label="thick", style=Style(width=3))
    return current()


def messages() -> Graph:
    """BPMN message flows between two pools, and BPMN colors overridden."""
    graph()
    with pool("Customer") as p, p.lane("Buyer", style=Style(fill="#fff3e0")):
        s = start()
        t = task("Order").right_of(s)
        e = end().right_of(t)
    with pool("Shop", style=Style(fill="#c8e6c9")):
        r = start(style=Style(fill="#bbdefb", stroke="#1565c0")).below(s, amount=2)
        g = xor_gate(style=Style(fill="#eeeeee")).right_of(r)
        u = task("Ship").right_of(g)
    sequence(s, t, e)
    sequence(r, g, u)
    message(t, r, label="order")
    message(u, e, label="parcel", style=Style(stroke="#1565c0"))
    return current()


SCENES: dict[str, Callable[[], Graph]] = {
    "basic": basic,
    "bpmn_pool": bpmn_pool,
    "bubble_sort": bubble_sort,
    "formatting": formatting,
    "labels": labels,
    "lanes": lanes,
    "styles": styles,
    "messages": messages,
}
