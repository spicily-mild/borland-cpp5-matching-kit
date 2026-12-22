# SPDX-License-Identifier: GPL-3.0-or-later
# Settings of the worked example for Borland C++ 5.02. Load them once in your shell, from the kit's folder: . example/with_5.02.sh
: "${WINEPREFIX:=$HOME/.wine-bc5}" "${BC5_DIR:=C:\\BC5}" "${LIBDIR:=$BC5_DIR\\LIB}" "${PYTHON:=$PWD/.venv/bin/python}"
lib=$WINEPREFIX/drive_c/BC5/LIB; C0X32=$lib/C0X32.OBJ CW32=$lib/CW32.LIB CW32MT=$lib/CW32MT.LIB
MAIN=0x401108 LIBRARY=0x4012b4 CLAMPTO=0x4011d4 SPREAD=0x401220 PROJECT=project.json
export WINEPREFIX BC5_DIR LIBDIR PYTHON PROJECT
