# Contributing

`cutproof/cutproof_lines.py` is only geometry and runs without Inkscape. `cutproof/cutproof.py` reads the drawing.

```sh
PYTHONPATH=/usr/share/inkscape/extensions python3 -m pytest tests   # where Inkscape keeps its own extensions
bash tests/inkscape.sh                                              # in the real Inkscape
```

A new check needs a drawing in `CASES` that has the problem, and one that looks alike and is fine. A check that cries wolf is worse than none.
