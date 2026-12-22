import io, math, pathlib, sys, time

import inkex
import pytest

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "cutproof"))
import cutproof
from cutproof_lines import Cuts, line, without

LINE = 'style="fill:none;stroke:#ff0000;stroke-width:0.1"'


def svg(body, head='width="200mm" height="100mm" viewBox="0 0 200 100"'):
    text = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" {head}>{body}</svg>'
    return inkex.load_svg(io.BytesIO(text.encode())).getroot()


def kinds(body, **more):
    return " ".join(f.kind for f in cutproof.look(svg(body, **more)))


def rect(x, y, w, h, extra=LINE):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" {extra}/>'


def path(d, extra=LINE):
    return f'<path d="{d}" {extra}/>'


CASES = {
    "one box": (rect(10, 10, 20, 20), ""),
    "the same box twice": (rect(10, 10, 20, 20) * 2, "double"),
    "two boxes with a shared edge": (rect(10, 10, 20, 20) + rect(30, 10, 20, 20), "double"),
    "a shared part of an edge": (rect(10, 10, 20, 20) + rect(30, 25, 20, 20), "double"),
    "boxes that touch in a corner": (rect(10, 10, 20, 20) + rect(30, 30, 20, 20), ""),
    "boxes beside each other": (rect(10, 10, 20, 20) + rect(30.2, 10, 20, 20), ""),
    "lines that cross": (path("M 10 10 L 50 50") + path("M 10 50 L 50 10"), ""),
    "the other way round": (path("M 10 10 L 50 50") + path("M 50 50 L 10 10"), "double"),
    "there and back in one path": (path("M 10 10 L 50 50 L 10 10"), "double"),
    "a circle twice": ('<circle cx="50" cy="50" r="20" %s/>' % LINE * 1 + '<circle cx="50" cy="50" r="20" %s/>' % LINE, "double"),
    "circles in each other": ('<circle cx="50" cy="50" r="20" %s/>' % LINE + '<circle cx="50" cy="50" r="19" %s/>' % LINE, ""),
    "moved onto the other": (rect(10, 10, 20, 20) + f'<g transform="translate(5,5) scale(2)">{rect(2.5, 2.5, 10, 10)}</g>', "double"),
    "cut and engraved": (rect(10, 10, 20, 20) + rect(10, 10, 20, 20, 'style="fill:none;stroke:#0000ff"'), ""),
    "a filled shape under its outline": (rect(10, 10, 20, 20) + rect(10, 10, 20, 20, 'style="fill:#000;stroke:none"'), ""),
    "a gap": (path("M 10 10 H 50 V 50 H 10 V 10.4"), "open"),
    "a line that is meant to be open": (path("M 10 10 H 50 V 50 H 10 V 20"), ""),
    "closed by hand": (path("M 10 10 H 50 V 50 H 10 V 10"), ""),
    "a dot": (rect(10, 10, 0.4, 0.4), "tiny"),
    "outside": (rect(190, 10, 20, 20), "outside"),
    "a text": ('<text x="10" y="20">Hi</text>', "text"),
    "clipped": ('<defs><clipPath id="c"><rect width="9" height="9"/></clipPath></defs>' + rect(10, 10, 20, 20, LINE + ' clip-path="url(#c)"'), "clip"),
    "a clone": (rect(10, 10, 20, 20, LINE + ' id="r"') + '<use xlink:href="#r" x="40"/>', "clone"),
    "hidden": (rect(10, 10, 20, 20, 'style="display:none;stroke:red"'), "hidden"),
    "in a hidden layer": (f'<g style="display:none">{rect(10, 10, 20, 20)}</g>', "hidden"),
    "without line and fill": (rect(10, 10, 20, 20, 'style="fill:none;stroke:none"'), "hidden"),
    "a picture": ('<image x="10" y="10" width="20" height="20" xlink:href="data:,"/>', "picture"),
    "definitions are not drawn": (f"<defs>{rect(10, 10, 20, 20) * 2}</defs>", ""),
    "nothing": ("", ""),
}


@pytest.mark.parametrize("name", CASES)
def test_finds(name):
    body, want = CASES[name]
    assert kinds(body) == want


def test_page_size():
    assert kinds("", head='width="800" height="600" viewBox="0 0 800 600"') == "size"
    assert kinds("", head='viewBox="0 0 800 600"') == "size"
    assert kinds("", head='width="8in" height="6in" viewBox="0 0 800 600"') == ""


def test_measures_in_millimetres():
    # 0.4 units are 1.2 mm here, so this gap is no accident
    big = 'width="600mm" height="300mm" viewBox="0 0 200 100"'
    assert kinds(path("M 10 10 H 50 V 50 H 10 V 10.4"), head=big) == ""
    found = cutproof.look(svg(rect(10, 10, 20, 20) * 2, head=big))
    assert found[0].title == "240 mm would be cut twice"


def total(root):
    d = cutproof.Drawing(root)
    return sum(math.dist(s[0], s[3]) for e, _ in cutproof.visible_things(root) if isinstance(e, cutproof.SHAPES) for p in d.lines(e) for s in p)


@pytest.mark.parametrize("body, length", [
    (rect(10, 10, 20, 20) * 2, 80),
    (rect(10, 10, 20, 20) + rect(30, 10, 20, 20), 140),
    (rect(10, 10, 20, 20) + rect(30, 25, 20, 20), 155),
    (rect(10, 10, 20, 20) + f'<g transform="translate(5,5) scale(2)">{rect(12.5, 2.5, 10, 10)}</g>', 140),
    (path("M 10 10 H 50 V 50 H 10 V 10.4"), 160),
    (path("M 10 10 L 50 10 L 10 10"), 40),
])
def test_repairs(body, length):
    root = svg(body)
    cutproof.look(root, repair=True)
    assert total(root) == pytest.approx(length, abs=0.01)
    assert cutproof.look(root) == []
    before = root.tostring()
    cutproof.look(root, repair=True)
    assert root.tostring() == before, "a second repair changes nothing"


def test_repair_keeps_what_is_fine():
    root = svg(rect(10, 10, 20, 20) + path("M 60 10 C 70 0 80 20 90 10") + '<text x="1" y="9">Hi</text>')
    before = root.tostring()
    assert cutproof.look(root, repair=True) == (0, 0.0, 0, [])
    assert root.tostring() == before


def test_repair_leaves_fills_alone():
    both = 'style="fill:#ddd;stroke:#f00"'
    root = svg(rect(10, 10, 20, 20, both) + rect(30, 10, 20, 20, both))
    before = root.tostring()
    assert len(cutproof.look(root, repair=True)[3]) == 1
    assert root.tostring() == before


def run(job, text, tmp_path):
    source, out = tmp_path / "in.svg", io.BytesIO()
    source.write_text(text)
    cutproof.CutProof().run([f"--job={job}", str(source)], output=out)
    return out.getvalue().decode()


def test_as_inkscape_calls_it(tmp_path, capsys):
    text = '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="100mm" viewBox="0 0 200 100">' + rect(10, 10, 20, 20) * 2 + '<text x="1" y="9">Hi</text></svg>'
    marked = run("check", text, tmp_path)
    said = capsys.readouterr().err
    assert "2 things to look at" in said and "80 mm would be cut twice" in said
    assert marked.count("<circle") >= 2
    again = run("check", marked, tmp_path)
    # Nothing at all means for Inkscape that the drawing stays as it is
    assert not again or again.count("<circle") == marked.count("<circle"), "the marks are not checked"
    assert "2 things to look at" in capsys.readouterr().err
    assert "<circle" not in run("clear", marked, tmp_path)
    fixed = run("repair", marked, tmp_path)
    assert fixed.count("<rect") == 1 and "<circle" not in fixed


def test_intervals():
    assert without((0, 10), [(2, 4), (3, 6)]) == [(0, 2), (6, 10)]
    assert without((0, 10), [(0, 10)]) == []


def test_long_lines_and_all_angles():
    for degrees in range(0, 360, 7):
        a = math.radians(degrees)
        p = lambda t: (100 + math.cos(a) * t, 100 + math.sin(a) * t)
        cuts = Cuts()
        assert cuts.add(line(p(0), p(50)))[0] == 0
        again, rest = cuts.add(line(p(70), p(30)))
        assert again == pytest.approx(20) and len(rest) == 1


def test_many_lines_quickly():
    cuts, t = Cuts(), time.time()
    twice = 0
    for i in range(150):
        for j in range(100):
            twice += cuts.add(line((i * 2, j * 2), (i * 2 + 2, j * 2)))[0] + cuts.add(line((i * 2, j * 2), (i * 2, j * 2 + 2)))[0]
    assert twice == 0
    assert time.time() - t < 10


def test_finds_every_overlap():
    """Compares the quick search with a slow and simple one."""
    import random
    rnd = random.Random(5)
    for _ in range(300):
        a = rnd.uniform(0, math.tau)
        x, y = rnd.uniform(-500, 500), rnd.uniform(-500, 500)
        p = lambda t: (x + math.cos(a) * t, y + math.sin(a) * t)
        ends = [sorted(rnd.uniform(0, rnd.choice((3, 30, 300))) for _ in range(2)) for _ in range(2)]
        if min(e[1] - e[0] for e in ends) < 1:
            continue
        both = min(ends[0][1], ends[1][1]) - max(ends[0][0], ends[1][0])
        cuts = Cuts()
        cuts.add(line(p(ends[0][0]), p(ends[0][1])))
        again, _rest = cuts.add(line(p(ends[1][1]), p(ends[1][0])))
        if both > 0.35:
            assert again == pytest.approx(both, abs=0.11)
        elif both < 0.25:
            assert again == 0


def test_simple_shapes():
    def bounds(body):
        document = svg(body)
        points = [p for part in cutproof.Drawing(document).lines(document[0]) for s in part for p in (s[0], s[3])]
        return [round(f(p[i] for p in points), 2) for i in (0, 1) for f in (min, max)]

    assert bounds(rect(10, 20, 30, 40)) == [10, 40, 20, 60]
    assert bounds(rect(10, 20, 30, 40, 'rx="5"')) == [10, 40, 20, 60]
    assert bounds('<circle cx="50" cy="40" r="10"/>') == [40, 60, 30, 50]
    assert bounds('<ellipse cx="50" cy="40" rx="10" ry="5"/>') == [40, 60, 35, 45]
    assert bounds('<line x1="1" y1="2" x2="3" y2="4"/>') == [1, 3, 2, 4]
