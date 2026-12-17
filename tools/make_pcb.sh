#!/bin/sh
# Rebuild the PCB from scratch: schematic -> netlist -> placed board -> autorouted board.
# Needs: KiCad 10 (macOS paths below), poppler (pdftocairo), Java 21+, Freerouting 2.x jar.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
PROJ=$(dirname "$HERE")
KPY=${KPY:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}
JAVA=${JAVA:-/opt/homebrew/opt/openjdk/bin/java}
JAR=${FREEROUTING_JAR:-$HOME/Documents/KiCad/9.0/3rdparty/plugins/app_freerouting_kicad-plugin/jar/freerouting-2.1.0.jar}
PASSES=${PASSES:-30}
WORK=$(mktemp -d)

python3 "$HERE/build.py" "$PROJ"                                   # schematic, symbols, footprints
pdftocairo -svg "$PROJ/reference/cf2.1_component_placement.pdf" "$WORK/place.svg"
python3 "$HERE/outline.py" "$WORK/place.svg" "$WORK/board_geom.json"
kicad-cli sch export netlist --format kicadsexpr -o "$WORK/cf.net" "$PROJ/crazyflie_2.1_plus.kicad_sch"
"$KPY" "$HERE/build_pcb.py" "$PROJ" "$WORK/cf.net" "$WORK/board_geom.json"
"$KPY" "$HERE/route_pcb.py" "$PROJ" "$JAR" "$JAVA" "$PASSES"
kicad-cli pcb drc --schematic-parity -o "$WORK/drc.rpt" "$PROJ/crazyflie_2.1_plus.kicad_pcb" || true
echo "DRC report: $WORK/drc.rpt"
