> **Note:** This project is no longer actively developed. The code and releases stay available.

# Cut Proof

**Is this drawing ready for the laser cutter?**

An Inkscape extension for everybody who cuts with a laser, a Cricut, a Silhouette or another plotter. It finds what goes wrong at the machine before you waste the material, puts a numbered ring on each place and repairs the usual two.

![A drawing with numbered rings where lines are cut twice, an outline is not closed and a text is still a text](docs/marked.png)

## Install

1. Download `cutproof.zip` from the [newest release](https://github.com/z00mggwp/cutproof/releases/latest).
2. In Inkscape, look under **Edit > Preferences > System** for **User extensions** and open that folder. Unpack the zip there.
3. Restart Inkscape. There is now **Extensions > Cut Proof** with **Check**, **Repair** and **Remove Marks**.

It is tested in Inkscape 1.4. In Inkscape 1.1 the checks are tested, but not the marks in the window. It needs nothing else and does not connect to the internet.

## What it finds

| | What happens at the machine | Repair |
| --- | --- | --- |
| **Lines that are cut twice** | Two boxes side by side share an edge, or a copy lies on the original. The beam goes there twice and burns the edge. | Keeps one of them |
| **Outlines that are not closed** | A gap that you can hardly see, and the piece does not come out | Closes gaps up to 1 mm |
| **Tiny pieces** | A forgotten dot burns away or falls through the grid | |
| **Text that is still text** | The machine does not have your font | |
| **Clipped and masked objects** | Most machines cut also what is clipped away | |
| **Clones** | Some programs leave them out | |
| **Things that you do not see** | Hidden objects are cut anyway by some programs | |
| **Outlines outside the page** | They are missing at the end | |
| **Pictures made of pixels** | Can be engraved, but nothing can cut along them | |
| **A page without a real size** | 72, 90 or 96 pixels to the inch: the part comes out too small or too large | |

For those without a repair, it tells you which menu to use.

**Two lines in different colours are not reported**, because then one is usually for cutting and the other for engraving. The same goes for a filled shape under its outline.

## Good to know

- Save your drawing first. Repair can be undone with Ctrl+Z.
- After a repair, a box whose edge was shared is open on that side. It still comes out, since its neighbour cuts that edge. Filled shapes stay as they are, because their fill would change.
- Rings are on a layer of their own. Remove them before you cut.
- It knows drawings. Power, speed and the width of the beam are up to you.

MIT
