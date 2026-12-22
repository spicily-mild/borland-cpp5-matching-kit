@echo off
rem NOT TRIED ON WINDOWS. Makes the "unknown" program: example\out\target.exe. Run from the kit's folder: example\build_target.bat
rem Needs the compiler's BIN folder in PATH. LIBDIR: the compiler's library folder.
setlocal
if "%LIBDIR%"=="" set LIBDIR=C:\BC5\LIB
cd /d "%~dp0"
if exist out rmdir /s /q out
mkdir out\answer
copy target\*.* out\answer >nul
cd out\answer
bcc32 -c -5 -O2 -k- -x- shapes.cpp main.cpp || exit /b 1
brcc32 -foshapes.res shapes.rc || exit /b 1
>link.rsp echo -L%LIBDIR% -c -m -M -s -Tpe -ap c0x32.obj+
>>link.rsp echo main.obj+
>>link.rsp echo shapes.obj
>>link.rsp echo target.exe
>>link.rsp echo target.map
>>link.rsp echo import32.lib cw32.lib
>>link.rsp echo.
>>link.rsp echo shapes.res
ilink32 @link.rsp || exit /b 1
move target.exe .. >nul
dir ..\target.exe
