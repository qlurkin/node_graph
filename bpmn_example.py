from node_graph import graph, save
from node_graph.bpmn import end, pool, sequence, start, task, xor_gate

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

save("bpmn.svg")
