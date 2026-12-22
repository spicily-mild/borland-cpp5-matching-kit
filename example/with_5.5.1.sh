# SPDX-License-Identifier: GPL-3.0-or-later
# Settings of the worked example for the free Borland C++ 5.5.1. Load them once in your shell, from the kit's folder: . example/with_5.5.1.sh
: "${WINEPREFIX:=$HOME/.wine-bcc55}" "${BC5_DIR:=C:\\BCC55}" "${LIBDIR:=$BC5_DIR\\LIB}" "${PYTHON:=$PWD/.venv/bin/python}"
lib=$WINEPREFIX/drive_c/BCC55/Lib; C0X32=$lib/c0x32.obj CW32=$lib/cw32.lib CW32MT=$lib/cw32mt.lib
MAIN=0x401150 LIBRARY=0x4012fc CLAMPTO=0x40121c SPREAD=0x401268 PROJECT=project55.json
export WINEPREFIX BC5_DIR LIBDIR PYTHON PROJECT
