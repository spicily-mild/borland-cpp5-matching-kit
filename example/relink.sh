#!/bin/sh
# Links the delinked main.obj with YOUR shapes.obj (example/out/mine/) and compares the result with target.exe.
# Run from the kit's folder: sh example/relink.sh     PYTHON: a python3 that has capstone (default python3)
set -e
here=$(cd "$(dirname "$0")" && pwd); wine=$here/../tools/wine
: "${ILINK32:=$wine/ilink32}" "${LIBDIR:=C:\\BC5\\LIB}" "${PYTHON:=python3}"
"$PYTHON" -I "$here/make_spec.py" > /dev/null
"$PYTHON" -I "$here/../tools/delink.py" "$here/out/target.exe" "$here/out/main.json" "$here/out/mine/main.obj"
cd "$here/out/mine"
printf '%s\n' "-L$LIBDIR -c -m -M -s -Tpe -ap c0x32.obj+" 'main.obj+' 'shapes.obj' 'target.exe' 'target.map' 'import32.lib cw32.lib' '' > link.rsp
"$ILINK32" @link.rsp
"$PYTHON" -I "$here/../tools/cmp_exe.py" ../target.exe target.exe
