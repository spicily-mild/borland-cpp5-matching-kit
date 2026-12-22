#!/bin/sh
# Links YOUR shapes.obj (example/out/mine/) with main, cut out of target.exe, and compares the result with target.exe.
# Run from the kit's folder: sh example/relink.sh     PYTHON: a python3 that has capstone (default python3)
# PROJECT: the project file (default project.json; project55.json for Borland C++ 5.5.1)
here=$(cd "$(dirname "$0")" && pwd)
: "${ILINK32:=$here/../tools/wine/ilink32}" "${PYTHON:=python3}" "${PROJECT:=project.json}"
"$PYTHON" -I "$here/../tools/relink.py" "$here/$PROJECT" --ilink "$ILINK32" --out "$here/out/relink"
