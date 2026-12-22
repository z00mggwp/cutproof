#!/bin/bash
# Installs the extension in the real Inkscape, checks and repairs the example there, and makes the picture
set -e
cd "$(dirname "$0")/.."
D="$(inkscape --user-data-directory)/extensions/cutproof"; mkdir -p "$D" dist; cp cutproof/*.py cutproof/*.inx "$D"
A=io.github.z00mggwp.cutproof
inkscape --action-list | grep "$A"
inkscape tests/example.svg --actions="$A.check.noprefs;export-filename:dist/marked.svg;export-plain-svg;export-do" 2>&1 | tee dist/said.txt
grep -q "would be cut twice" dist/said.txt
grep -q "cutproof-marks" dist/marked.svg
inkscape dist/marked.svg --export-type=png --export-filename=dist/marked.png --export-width=1440 --export-background=white
inkscape dist/marked.svg --actions="$A.repair.noprefs;export-filename:dist/repaired.svg;export-plain-svg;export-do" 2>&1 | tee dist/repair.txt
grep -q "Removed double lines" dist/repair.txt
inkscape dist/repaired.svg --actions="$A.check.noprefs" 2>&1 | tee dist/after.txt
! grep -E "cut twice|not closed" dist/after.txt
