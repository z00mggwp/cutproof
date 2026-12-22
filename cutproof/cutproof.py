"""Cut Proof: is this drawing ready for a laser cutter or a cutting plotter?

https://github.com/z00mggwp/cutproof, MIT license
"""
import inkex
from inkex.paths import CubicSuperPath, Path

from cutproof_lines import Cuts, at, dist, line

LAYER = "cutproof-marks"
SHAPES = (inkex.PathElement, inkex.Rectangle, inkex.Circle, inkex.Ellipse, inkex.Line, inkex.Polyline, inkex.Polygon)
NOT_DRAWN = {"defs", "symbol", "clipPath", "mask", "marker", "pattern", "namedview", "metadata", "style", "script", "title", "desc"}
OPEN = 1.0  # mm: ends that are closer were meant to meet
TINY = 1.0  # mm: a smaller piece falls through the grid or burns away


class Finding:
    def __init__(self, kind, title, why, points=(), elements=(), owners=()):
        self.kind, self.title, self.why = kind, title, why
        self.points, self.elements = list(points), list(elements)
        self.owners = list(owners)  # the object of each point


def name(element):
    return element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""


def number(value, default=1.0):
    try:
        text = str(value).strip()
        return float(text[:-1]) / 100 if text.endswith("%") else float(text)
    except ValueError:
        return default


def to_page(element):
    """How the element is moved and scaled on the page. Inkscape 1.1 mixes the size of the page into its own answer."""
    total = inkex.Transform()
    while element is not None and element.getparent() is not None:
        move = inkex.Transform(element.get("transform"))
        total = move @ total if hasattr(move, "__matmul__") else move * total
        element = element.getparent()
    return total


def shape(element):
    """The outline of a simple shape. Inkscape 1.1 would turn its numbers into pixels first."""
    def get(key, default="0"):
        value = element.get(key) or default
        return in_mm(value) * 96 / 25.4

    tag = name(element)
    if tag == "line":
        return f"M {get('x1')} {get('y1')} L {get('x2')} {get('y2')}"
    if tag in ("circle", "ellipse"):
        x, y = get("cx"), get("cy")
        a, b = (get("r"), get("r")) if tag == "circle" else (get("rx"), get("ry"))
        return f"M {x + a} {y} A {a} {b} 0 0 1 {x} {y + b} A {a} {b} 0 0 1 {x - a} {y} A {a} {b} 0 0 1 {x} {y - b} A {a} {b} 0 0 1 {x + a} {y} Z"
    if tag == "rect":
        x, y, w, h = get("x"), get("y"), get("width"), get("height")
        a, b = get("rx", element.get("ry") or "0"), get("ry", element.get("rx") or "0")
        a, b = min(a, w / 2), min(b, h / 2)
        if a <= 0 or b <= 0:
            return f"M {x} {y} H {x + w} V {y + h} H {x} Z"
        return (f"M {x + a} {y} H {x + w - a} A {a} {b} 0 0 1 {x + w} {y + b} V {y + h - b} A {a} {b} 0 0 1 {x + w - a} {y + h} "
                f"H {x + a} A {a} {b} 0 0 1 {x} {y + h - b} V {y + b} A {a} {b} 0 0 1 {x + a} {y} Z")
    return None


def visible_things(node, hidden=False):
    """Everything that is drawn, as (element, is it hidden?), without marks and definitions."""
    for child in node:
        tag = name(child)
        if not tag or tag in NOT_DRAWN or child.get("id") == LAYER:
            continue
        style = child.style
        away = hidden or style.get("display") == "none" or number(style.get("opacity", "1")) == 0
        yield child, away
        if tag in ("g", "a", "svg", "switch"):
            yield from visible_things(child, away)


class Drawing:
    def __init__(self, svg):
        self.svg = svg
        box = [float(v) for v in (svg.get("viewBox") or "").replace(",", " ").split()]
        width = svg.get("width") or ""
        self.real_size = bool(width) and width.strip().endswith(("mm", "cm", "in", "pt", "pc"))
        width_mm = None
        if width and not width.strip().endswith("%"):
            width_mm = in_mm(width)
        if len(box) == 4 and box[2] and box[3]:
            self.left, self.top, self.width, self.height = box
            self.mm = width_mm / box[2] if width_mm else 25.4 / 96
        else:
            self.mm = 25.4 / 96
            self.left = self.top = 0
            self.width = (width_mm or 0) / self.mm
            height = svg.get("height") or ""
            self.height = 0 if not height or height.strip().endswith("%") else in_mm(height) / self.mm

    def lines(self, element):
        """The outline as a list of parts, each a list of curves with four points, in mm."""
        path = shape(element) or (element.path if isinstance(element, inkex.PathElement) else element.get_path())
        curves = Path(path).to_absolute().transform(to_page(element)).to_superpath()
        parts = []
        for sub in curves:
            points = [tuple(tuple(v * self.mm for v in p) for p in knot) for knot in sub]
            segments = [(a[1], a[2], b[0], b[1]) for a, b in zip(points, points[1:])]
            # A closed path may bring a last line of no length along
            parts.append([s for s in segments if max(dist(s[0], p) for p in s[1:]) > 1e-4])
        return [p for p in parts if p]

    def write(self, element, parts):
        """The opposite of lines(): puts them back into the element."""
        path = Path()
        for part in parts:
            end = None
            for a, b, c, d in part:
                a, b, c, d = (tuple(v / self.mm for v in p) for p in (a, b, c, d))
                if end is None or dist(a, end) > 1e-6:
                    path.append(inkex.paths.Move(*a))
                path.append(inkex.paths.Curve(*b, *c, *d))
                end = d
            if part and dist(part[0][0], part[-1][3]) < 1e-3:
                path.append(inkex.paths.ZoneClose())
        path = path.transform(-to_page(element))
        if isinstance(element, inkex.PathElement):
            target = element
        else:
            target = inkex.PathElement()
            for key in ("id", "style", "class", "transform", "stroke", "stroke-width", "fill"):
                if element.get(key) is not None:
                    target.set(key, element.get(key))
            element.getparent().replace(element, target)
        for key in list(target.attrib):
            # Inkscape would draw a star or a spiral again from these
            if "sodipodi" in key or key.endswith("original-d") or key.endswith("path-effect"):
                del target.attrib[key]
        target.path = path


def painted(element):
    """(colour of the line or None, is it filled?)"""
    # Inkscape 1.1 and older have only composed_style
    style = element.specified_style() if hasattr(inkex.BaseElement, "specified_style") else element.composed_style()
    stroke = str(style.get("stroke", "none")).lower()
    if number(style.get("stroke-opacity", "1")) == 0:
        stroke = "none"
    fill = str(style.get("fill", "black")).lower()
    return (None if stroke in ("none", "") else stroke), fill not in ("none", "") and number(style.get("fill-opacity", "1")) > 0


def in_mm(size):
    """"8in" is 203.2. The converter of Inkscape changed between its versions."""
    size = size.strip()
    for unit, mm in (("mm", 1), ("cm", 10), ("in", 25.4), ("pt", 25.4 / 72), ("pc", 25.4 / 6), ("px", 25.4 / 96)):
        if size.endswith(unit):
            return number(size[:-2], 0.0) * mm
    return number(size, 0.0) * 25.4 / 96


def count(n, one, many):
    return f"1 {one}" if n == 1 else f"{n} {many}"


def length(mm):
    return f"{mm:.0f} mm" if mm < 1000 else f"{mm / 1000:.1f} m"


def look(svg, repair=False):
    """Returns the findings. With repair, corrects what can be corrected without asking."""
    drawing = Drawing(svg)
    things = list(visible_things(svg))
    double, double_mm, open_ends, tiny, outside = [], 0.0, [], [], []
    texts, pictures, clipped, clones, hidden, filled_double = [], [], [], [], [], []
    repaired_double = repaired_open = 0
    cuts = {}
    for element, away in things:
        tag = name(element)
        if away:
            if isinstance(element, SHAPES) or tag in ("text", "image", "use"):
                hidden.append(element)
            continue
        if element.get("clip-path", "none") != "none" or element.get("mask", "none") != "none" \
                or str(element.style.get("clip-path", "none")) != "none" or str(element.style.get("mask", "none")) != "none":
            clipped.append(element)
        if tag in ("text", "flowRoot"):
            texts.append(element)
        elif tag == "image":
            pictures.append(element)
        elif tag == "use":
            clones.append(element)
        if not isinstance(element, SHAPES):
            continue
        stroke, filled = painted(element)
        if not stroke and not filled:
            hidden.append(element)
            continue
        parts = drawing.lines(element)
        if not parts:
            continue

        # Ends that nearly meet
        changed = False
        for part in parts:
            first, last = part[0][0], part[-1][3]
            gap = dist(first, last)
            size = max(max(p[i] for s in part for p in s) - min(p[i] for s in part for p in s) for i in (0, 1))
            if 1e-3 < gap < OPEN and size > 3 * OPEN and len(part) > 1:
                if repair:
                    part.append(line(last, first))
                    changed = True
                    repaired_open += 1
                else:
                    open_ends.append((first, element, gap))
            if size < TINY:
                tiny.append((first, element))
            page = (drawing.left * drawing.mm, drawing.top * drawing.mm, (drawing.left + drawing.width) * drawing.mm, (drawing.top + drawing.height) * drawing.mm)
            if drawing.width and drawing.height and any(not (page[0] - 0.1 <= p[0] <= page[2] + 0.1 and page[1] - 0.1 <= p[1] <= page[3] + 0.1)
                                                        for s in part for p in (s[0], at(s, 0.5), s[3])):
                outside.append((first, element))

        # Lines on each other. A line in another colour is another job, such as engraving.
        known = cuts.setdefault(stroke or "filled", Cuts())
        kept, twice = [], 0.0
        for part in parts:
            new = []
            for s in part:
                again, rest = known.add(s)
                if again:
                    twice += again
                    if not repair:
                        double.append((at(s, 0.5), element, again))
                new += rest
            kept.append(new)
        if twice:
            double_mm += twice
            whole = not any(kept)
            if repair and (whole or not filled):
                repaired_double += 1
                if whole:
                    element.getparent().remove(element)
                    continue
                parts, changed = [p for p in kept if p], True
            elif repair:
                filled_double.append(element)
        if changed:
            drawing.write(element, parts)

    if repair:
        return repaired_double, double_mm, repaired_open, filled_double

    found = []

    def add(kind, title, why, spots=(), elements=()):
        found.append(Finding(kind, title, why, [s[0] for s in spots], elements or list(dict.fromkeys(s[1] for s in spots)), [s[1] for s in spots]))

    if double:
        add("double", f"{length(double_mm)} would be cut twice",
            "Lines lie on each other, often where two parts share an edge or after a copy. The second cut burns the edge and takes time.", double)
    if open_ends:
        add("open", f"{count(len(open_ends), 'outline is', 'outlines are')} not closed",
            "The ends nearly meet, but there is a gap. The piece stays attached there.", open_ends)
    if tiny:
        add("tiny", f"{count(len(tiny), 'piece is', 'pieces are')} smaller than {TINY:g} mm",
            "It burns away or falls through the grid. Often it is a dot that was drawn by accident.", tiny)
    if outside:
        add("outside", f"{count(len(outside), 'outline leaves', 'outlines leave')} the page", "Many machines cut only what is on the page.", outside)
    if texts:
        add("text", f"{count(len(texts), 'text is', 'texts are')} still a text" if len(texts) == 1 else f"{len(texts)} texts are still texts",
            "The machine may not have the font, and then the letters change or are missing. Select them and choose Path > Object to Path.", elements=texts)
    if clipped:
        add("clip", f"{count(len(clipped), 'object is', 'objects are')} clipped or masked",
            "Most machines ignore that and cut everything, also what you do not see. Choose Object > Clip > Release, and cut the shape with Path > Intersection.", elements=clipped)
    if clones:
        add("clone", f"{count(len(clones), 'clone', 'clones')}",
            "Some programs leave clones out. Choose Edit > Clone > Unlink Clone.", elements=clones)
    if hidden:
        add("hidden", f"{count(len(hidden), 'object that you do not see', 'objects that you do not see')}",
            "Hidden, or without a line and a fill. Some programs cut them anyway. Delete what you do not need.", elements=hidden)
    if pictures:
        add("picture", f"{count(len(pictures), 'picture', 'pictures')} made of pixels",
            "A laser can engrave it, but nothing can cut along it. For an outline, choose Path > Trace Bitmap.", elements=pictures)
    if not drawing.real_size:
        add("size", "The page has no real size",
            "It is given in pixels. Programs count 72, 90 or 96 of them to an inch, so your part may come out too small or too large. Set the format to mm in File > Document Properties.")
    return found


def clear(svg):
    for old in svg.xpath(f'//*[@id="{LAYER}"]'):
        old.getparent().remove(old)


def mark(svg, found):
    """Draws a ring with a number around each place."""
    drawing = Drawing(svg)
    layer = inkex.Layer.new("Cut Proof marks (delete before you cut)")
    layer.set("id", LAYER)
    unit = 1 / drawing.mm
    size = max(2.0, min(6.0, max(drawing.width, drawing.height) * drawing.mm / 60)) * unit
    for i, finding in enumerate(found, 1):
        points = [(x / drawing.mm, y / drawing.mm) for x, y in finding.points]
        owners = finding.owners if points else []
        if not points:
            for element in finding.elements:
                spot = place(element)
                if spot:
                    points.append(spot)
                    owners.append(element)
        shown = []
        for p, owner in zip(points, owners):
            # One ring is enough for things that are close together, and for a small object
            if len(shown) >= 200 or any(dist(p, q) < size * (8 if owner is other else 2.4) for q, other in shown):
                continue
            shown.append((p, owner))
            ring = inkex.Circle.new(p, size)
            ring.style = inkex.Style({"fill": "none", "stroke": "#d6006c", "stroke-width": str(size / 6)})
            label = inkex.TextElement()
            label.set("x", str(p[0] + size * 0.95))
            label.set("y", str(p[1] - size * 0.75))
            label.text = str(i)
            label.style = inkex.Style({"font-family": "sans-serif", "font-weight": "bold", "font-size": f"{size * 1.5}px", "fill": "#d6006c", "stroke": "none"})
            layer.append(ring)
            layer.append(label)
    if len(layer):
        svg.append(layer)


def place(element):
    """The middle of something without lines of its own. Good enough for a ring."""
    try:
        if name(element) == "image":
            x, y, w, h = (number(element.get(k), 0.0) for k in ("x", "y", "width", "height"))
            return tuple(to_page(element).apply_to_point((x + w / 2, y + h / 2)))
        if name(element) == "text":
            x = element.get("x") or next((t.get("x") for t in element if t.get("x")), "0")
            y = element.get("y") or next((t.get("y") for t in element if t.get("y")), "0")
            return tuple(to_page(element).apply_to_point((number(x.split()[0], 0.0), number(y.split()[0], 0.0))))
        box = element.bounding_box(to_page(element.getparent()))
        return tuple(box.center) if box else None
    except Exception:  # only the ring is missing then, the text still names the object
        return None


def report(found):
    if not found:
        return ("Nothing found. This drawing looks ready to cut.\n\n"
                "Cut Proof knows typical mistakes in a drawing. Material, power and speed are up to you.")
    out = [count(len(found), "thing", "things") + " to look at", ""]
    for i, f in enumerate(found, 1):
        out.append(f"{i}. {f.title}")
        out.append(f"   {f.why}")
        if f.elements and not f.points:
            ids = [e.get("id") for e in f.elements if e.get("id")]
            if ids:
                out.append("   " + ", ".join(ids[:8]) + (" ..." if len(ids) > 8 else ""))
        out.append("")
    if any(f.kind in ("double", "open") for f in found):
        out.append("Extensions > Cut Proof > Repair removes double lines and closes small gaps.")
    if any(f.points or f.elements for f in found):
        out.append("The rings with the numbers are on a layer of their own. Extensions > Cut Proof > Remove Marks takes them away.")
    return "\n".join(out).strip()


class CutProof(inkex.EffectExtension):
    def add_arguments(self, pars):
        pars.add_argument("--job", default="check", choices=["check", "repair", "clear"])

    def effect(self):
        clear(self.svg)
        if self.options.job == "check":
            found = look(self.svg)
            mark(self.svg, found)
            self.msg(report(found))
        elif self.options.job == "repair":
            double, mm, gaps, filled = look(self.svg, repair=True)
            done = []
            if double:
                done.append(f"Removed double lines in {count(double, 'object', 'objects')}.")
            if gaps:
                done.append(f"Closed {count(gaps, 'gap', 'gaps')}.")
            if filled:
                done.append(f"{count(len(filled), 'filled object still shares', 'filled objects still share')} an edge with another one. "
                            "Without that edge the fill would change. Take the fill away and repair again.")
            self.msg("\n".join(done) or "There was nothing to repair.")


if __name__ == "__main__":
    CutProof().run()
