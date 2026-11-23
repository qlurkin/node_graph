from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .frames import Frame

Point = tuple[float, float]


class Direction(Enum):
    NORTH = (0, -1)
    EAST = (1, 0)
    SOUTH = (0, 1)
    WEST = (-1, 0)

    @property
    def vector(self) -> Point:
        return self.value

    @property
    def horizontal(self) -> bool:
        return self.value[1] == 0


@dataclass
class Shape:
    width: float
    height: float
    draw: Callable[[float, float], str]


Decoration = Callable[[str], Shape]
Arrow = Callable[[Point, Point], str]


@dataclass
class FrameDrawing:
    """Dessin d'un cadre: SVG, et débordement hors du rectangle (à gauche / au-dessus)."""

    svg: str
    left: float = 0
    top: float = 0


# (label, x, y, largeur, hauteur) -> dessin
FrameDecoration = Callable[[str | None, float, float, float, float], FrameDrawing]


@dataclass(eq=False)
class Node:
    content: str
    decoration: Decoration
    row: int = 0
    col: int = 0
    xlabel: str | None = None
    xpos: Direction = Direction.NORTH
    xgap: float = 5
    frame: Frame | None = None

    def delta(self, other: Node, drow: int = 0, dcol: int = 0) -> Node:
        self.row, self.col = other.row + drow, other.col + dcol
        return self

    def below(self, other: Node) -> Node:
        return self.delta(other, drow=1, dcol=0)

    def above(self, other: Node) -> Node:
        return self.delta(other, drow=-1, dcol=0)

    def right_of(self, other: Node) -> Node:
        return self.delta(other, drow=0, dcol=1)

    def left_of(self, other: Node) -> Node:
        return self.delta(other, drow=0, dcol=-1)


@dataclass
class Link:
    source: Node
    target: Node
    label: str | None = None
    start: Arrow | None = None
    end: Arrow | None = None
    start_dir: Direction | None = None
    end_dir: Direction | None = None


@dataclass
class Graph:
    gapx: float = 10
    gapy: float = 10
    nodes: list[Node] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    frames: list[Frame] = field(default_factory=list)
    frame: Frame | None = None  # cadre en cours de déclaration


_current = Graph()


def current() -> Graph:
    return _current


def reset(g: Graph) -> Graph:
    global _current
    _current = g
    return g
