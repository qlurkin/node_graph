"""Routing benchmark on random grid graphs.

Usage::

    uv run python benchmarks/routing.py 9 12 16

For each size N, N nodes are placed on a square grid and linked by N random
links. The script prints the routing time, the number of searches, and quality
measures of the result (conflicts, total length, bends): an optimization that
must not change the routes must not change them either.
"""

from __future__ import annotations

import random
import sys
import time

from node_graph import graph, link, node, routing
from node_graph.arrows import arrow
from node_graph.core import Graph, current
from node_graph.decorations import rounded_box
from node_graph.render import _layout_and_route


def build(n: int, seed: int = 1) -> Graph:
    """Build a random graph of ``n`` nodes and ``n`` links."""
    graph()
    nodes = [node(f"N{i}", rounded_box(4)) for i in range(n)]
    k = round(n**0.5)
    for i, nd in enumerate(nodes):
        nd.row, nd.col = divmod(i, k)
    random.seed(seed)
    for _ in range(n):
        link(*random.sample(nodes, 2), end=arrow)
    return current()


def main() -> None:
    """Run the benchmark for the sizes given on the command line."""
    searches = 0
    find_path = routing.find_path

    def counted(*args, **kwargs):
        nonlocal searches
        searches += 1
        return find_path(*args, **kwargs)

    routing.find_path = counted
    for n in map(int, sys.argv[1:] or ["9", "12"]):
        g = build(n)
        searches = 0
        t = time.perf_counter()
        paths = _layout_and_route(g).paths
        dt = time.perf_counter() - t
        segs = [routing.segments(p) for p in paths]
        conflicts = (
            sum(
                routing.conflicts(p, [s for j, q in enumerate(segs) if j != i for s in q])
                for i, p in enumerate(paths)
            )
            // 2
        )
        length = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for q in segs for a, b in q)
        bends = sum(len(p) - 2 for p in paths)
        print(
            f"n={n:3d}  {dt:6.1f}s  searches={searches:5d}  "
            f"conflicts={conflicts}  length={length:.0f}  bends={bends}",
            flush=True,
        )


if __name__ == "__main__":
    main()
