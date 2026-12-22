@echo off
rem NOT TRIED ON WINDOWS. Compiles your attempt: example\attempt\shapes.cpp to example\out\mine\shapes.obj
rem Run from the kit's folder: example\build_mine.bat     Needs the compiler's BIN folder in PATH.
setlocal
cd /d "%~dp0"
if not exist out\mine mkdir out\mine
copy attempt\shapes.* out\mine >nul
cd out\mine
bcc32 -c -5 -O2 -k- -x- shapes.cpp
