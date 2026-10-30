#!/bin/bash
# Build the Canon't EOS 128D body: carrier model, parts, checks, STLs, renders.
# Needs the FreeCAD flatpak (1.1) and the KiCad flatpak (10.x, for the carrier model).
set -e
cd "$(dirname "$0")"
mkdir -p build stl
# The editor's AppImage environment breaks flatpak apps
k(){ env -u APPDIR -u APPIMAGE -u LD_LIBRARY_PATH -u PERLLIB -u GSETTINGS_SCHEMA_DIR -u QT_PLUGIN_PATH "$@"; }

k flatpak run --command=kicad-cli org.kicad.KiCad pcb export step --drill-origin --subst-models --force \
    -o "$PWD/build/carrier.step" "$PWD/../eos128d_carrier/eos128d_carrier.kicad_pcb" >/dev/null
k flatpak run --command=FreeCADCmd org.freecad.FreeCAD "$PWD/body.py" 2>&1 \
    | grep -E "valid=|collisions|  [a-z_]+ x |skipped|Error|Traceback|done"
k flatpak run --command=python3 org.freecad.FreeCAD "$PWD/render.py"
