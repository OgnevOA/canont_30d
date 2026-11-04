#!/bin/bash
# Build the ADNS-3080 case: checks, print-ready STLs, preview pictures.
# Needs the FreeCAD flatpak.
set -e
cd "$(dirname "$0")"
# The editor's AppImage environment breaks flatpak apps
k(){ env -u APPDIR -u APPIMAGE -u LD_LIBRARY_PATH -u PERLLIB -u GSETTINGS_SCHEMA_DIR -u QT_PLUGIN_PATH "$@"; }
k flatpak run --command=FreeCADCmd org.freecad.FreeCAD "$PWD/case.py" 2>&1 \
    | grep -E "valid=|collision|front|wrote|Error|Traceback|done|rror"
k flatpak run --command=python3 org.freecad.FreeCAD "$PWD/render.py"
