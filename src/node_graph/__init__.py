from __future__ import annotations

from pathlib import Path

from .core import Arrow, Decoration, Direction, Graph, Link, Node, current, reset
from .decorations import plain
from .frames import Frame
from .render import render

__all__ = ["Direction", "Frame", "Link", "Node", "graph", "link", "main", "node", "save"]


def graph(gap: float = 10, gapx: float | None = None, gapy: float | None = None) -> Graph:
    """Démarre un nouveau graphe. `gap` fixe gapx et gapy, sauf s'ils sont donnés."""
    return reset(Graph(gapx=gap if gapx is None else gapx, gapy=gap if gapy is None else gapy))


def node(
    content: str = "",
    decoration: Decoration = plain,
    xlabel: str | None = None,
    xpos: Direction = Direction.NORTH,
    xgap: float = 5,
) -> Node:
    """Crée un nœud. `xlabel` est un label externe placé au côté `xpos`
    du nœud, à une distance `xgap`."""
    nodes = current().nodes
    n = Node(content, decoration, xlabel=xlabel, xpos=xpos, xgap=xgap, frame=current().frame)
    nodes.append(n)
    return n


def link(
    source: Node,
    target: Node,
    label: str | None = None,
    start: Arrow | None = None,
    end: Arrow | None = None,
    start_dir: Direction | None = None,
    end_dir: Direction | None = None,
) -> Link:
    new_link = Link(source, target, label, start, end, start_dir, end_dir)
    current().links.append(new_link)
    return new_link


def save(path: str | Path) -> None:
    Path(path).write_text(render(current()), encoding="utf-8")


def main() -> None:
    print("node-graph: voir README.md")
