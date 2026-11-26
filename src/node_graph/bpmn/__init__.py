"""BPMN 2.0 diagrams.

Example::

    from node_graph import graph, save
    from node_graph.bpmn import end, pool, sequence, start, task

    graph()

    with pool("Pool Name") as p:
        with p.lane("Lane 1"):
            s = start()
            a = task("Action 1").right_of(s)
        with p.lane("Lane 2"):
            e = end().below(a)

    sequence(s, a, e)
    save("bpmn.svg")
"""

from .flows import flow, message, sequence
from .nodes import and_gate, end, start, task, xor_gate
from .pool import Pool, pool

__all__ = [
    "Pool",
    "and_gate",
    "end",
    "flow",
    "message",
    "pool",
    "sequence",
    "start",
    "task",
    "xor_gate",
]
