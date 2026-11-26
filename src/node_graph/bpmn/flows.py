"""Sequence flows and message flows of BPMN diagrams."""

from __future__ import annotations

from .. import Link, Node, chain, link
from ..arrows import arrow, hollow_arrow, hollow_circle
from ..core import Arrow, Direction
from ..style import Style

MESSAGE_DASH = "6 4"


def sequence(
    *nodes: Node,
    label: str | None = None,
    start: Arrow | None = None,
    end: Arrow | None = arrow,
    start_label: str | None = None,
    end_label: str | None = None,
    unique: bool = False,
    style: Style | None = None,
) -> list[Link]:
    """Link consecutive nodes with sequence flows.

    This is :func:`node_graph.chain` with an arrow at the end of the links by default.

    Args:
        *nodes: The nodes to link, in order.
        label: Label of the links.
        start: Decoration of the start of the links.
        end: Decoration of the end of the links.
        start_label: Label near the start of the links.
        end_label: Label near the end of the links.
        unique: Whether the links form a single flow, see :func:`node_graph.chain`.
        style: Style of the links.

    Returns:
        The created links, in order.
    """
    return chain(
        *nodes,
        label=label,
        start=start,
        end=end,
        start_label=start_label,
        end_label=end_label,
        unique=unique,
        style=style,
    )


def flow(
    *nodes: Node,
    label: str | None = None,
    start: Arrow | None = None,
    end: Arrow | None = arrow,
    start_label: str | None = None,
    end_label: str | None = None,
    style: Style | None = None,
) -> list[Link]:
    """Link consecutive nodes with a single continuous flow.

    This is :func:`sequence` with ``unique=True``: only the start of the first link
    and the end of the last link are decorated.

    Args:
        *nodes: The nodes to link, in order.
        label: Label of the flow, put on the middle link.
        start: Decoration of the start of the flow.
        end: Decoration of the end of the flow.
        start_label: Label near the start of the flow.
        end_label: Label near the end of the flow.
        style: Style of the links.

    Returns:
        The created links, in order.
    """
    return sequence(
        *nodes,
        label=label,
        start=start,
        end=end,
        start_label=start_label,
        end_label=end_label,
        unique=True,
        style=style,
    )


def message(
    source: Node,
    target: Node,
    label: str | None = None,
    start_dir: Direction | None = None,
    end_dir: Direction | None = None,
    start_label: str | None = None,
    end_label: str | None = None,
    style: Style | None = None,
) -> Link:
    """Link two nodes with a message flow: dashed, from an empty circle to an empty arrow.

    Args:
        source: Node that sends the message.
        target: Node that receives it.
        label: Label of the flow, the name of the message for example.
        start_dir: Side of ``source`` the flow leaves from.
        end_dir: Side of ``target`` the flow arrives at.
        start_label: Label near the start of the flow.
        end_label: Label near the end of the flow.
        style: Style of the flow, over its dashes.

    Returns:
        The created link.
    """
    return link(
        source,
        target,
        label=label,
        start=hollow_circle,
        end=hollow_arrow,
        start_dir=start_dir,
        end_dir=end_dir,
        start_label=start_label,
        end_label=end_label,
        style=(style or Style()).over(Style(dash=MESSAGE_DASH)),
    )
