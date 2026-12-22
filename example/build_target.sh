#!/bin/sh
# Makes the "unknown" program: example/out/target.exe. Run from the kit's folder: sh example/build_target.sh
# BCC32 / BRCC32 / ILINK32: the commands to use (default: the Wine wrappers in tools/wine). LIBDIR: the compiler's library folder.
set -e
here=$(cd "$(dirname "$0")" && pwd); wine=$here/../tools/wine
: "${BCC32:=$wine/bcc32}" "${BRCC32:=$wine/brcc32}" "${ILINK32:=$wine/ilink32}" "${LIBDIR:=C:\\BC5\\LIB}"
rm -rf "$here/out"; mkdir -p "$here/out/answer"; cd "$here/out/answer"
cp ../../target/* .
"$BCC32" -c -5 -O2 -k- -x- shapes.cpp main.cpp
"$BRCC32" -foshapes.res shapes.rc
printf '%s\n' "-L$LIBDIR -c -m -M -s -Tpe -ap c0x32.obj+" 'main.obj+' 'shapes.obj' 'target.exe' 'target.map' 'import32.lib cw32.lib' '' 'shapes.res' > link.rsp
"$ILINK32" @link.rsp
mv target.exe ..                                    # out/answer/ is the answer key: a real project does not have it
ls -l ../target.exe
