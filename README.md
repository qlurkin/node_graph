# NodeGraph

Graph of nodes in SVG.

Largely made with IA

## Development

```sh
uv run pytest                     # run the tests
uv run pytest --update-snapshots  # accept intended changes of the reference SVGs
```

`tests/scenes.py` holds reference diagrams. For each one, the tests check that nodes
do not overlap, links are orthogonal, do not cross nodes and never meet each other,
and that the SVG is identical to `tests/snapshots/<name>.svg`. When a change of the
output is intended, open the new SVGs, then accept them with `--update-snapshots`.
