from node_graph import Direction, Frame, graph, link, node, save
from node_graph.arrows import arrow
from node_graph.decorations import diamond, rounded_box
from node_graph.frames import solid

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

save("graph.svg")
