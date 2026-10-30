#!/bin/bash
# Rebuild the GB sensor module from scratch: place, route, check, export.
# Needs the KiCad flatpak (org.kicad.KiCad, 10.x).
set -euo pipefail
cd "$(dirname "$0")"
here=$PWD

# An editor running as an AppImage leaks its library paths into child
# processes, and KiCad then tries to load its plugins from there.
kicad() {
    local cmd=$1; shift
    env -u APPDIR -u APPIMAGE -u LD_LIBRARY_PATH -u PERLLIB -u GSETTINGS_SCHEMA_DIR -u QT_PLUGIN_PATH \
        flatpak run --command="$cmd" org.kicad.KiCad "$@"
}

kicad python3 "$here/generate.py"
kicad python3 "$here/route.py"

mkdir -p build
kicad kicad-cli pcb drc --severity-all --refill-zones --exit-code-violations \
    --format json -o "$here/build/drc.json" "$here/gb_module.kicad_pcb"

rm -rf fab
mkdir -p fab/gerbers
kicad kicad-cli pcb export gerbers --use-drill-file-origin -o "$here/fab/gerbers/" \
    --layers F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts \
    "$here/gb_module.kicad_pcb"
kicad kicad-cli pcb export drill --format excellon --excellon-separate-th \
    -o "$here/fab/gerbers/" "$here/gb_module.kicad_pcb"
kicad kicad-cli pcb export pos --side back --format csv --units mm \
    -o "$here/fab/gb_module-bottom-pos.csv" "$here/gb_module.kicad_pcb"
kicad kicad-cli pcb export pdf --layers F.Cu,F.Silkscreen,Edge.Cuts \
    -o "$here/fab/gb_module-top.pdf" "$here/gb_module.kicad_pcb"
kicad kicad-cli pcb export pdf --layers B.Cu,B.Silkscreen,Edge.Cuts --mirror \
    -o "$here/fab/gb_module-bottom.pdf" "$here/gb_module.kicad_pcb"
(cd fab/gerbers && zip -q ../gb_module-gerbers.zip ./*)
cp bom.csv fab/gb_module-bom.csv

for side in top bottom; do
    kicad kicad-cli pcb render --side "$side" --width 1400 --height 1400 --quality basic \
        -o "$here/render_$side.png" "$here/gb_module.kicad_pcb"
done
echo "done: fab/gb_module-gerbers.zip"
