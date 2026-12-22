#!/bin/sh
# Compiles your attempt: example/attempt/shapes.cpp -> example/out/mine/shapes.obj. Run from the kit's folder: sh example/build_mine.sh
set -e
here=$(cd "$(dirname "$0")" && pwd); : "${BCC32:=$here/../tools/wine/bcc32}"
mkdir -p "$here/out/mine"; cd "$here/out/mine"; cp ../../attempt/shapes.* .
"$BCC32" -c -5 -O2 -k- -x- shapes.cpp
