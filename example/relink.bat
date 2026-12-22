@echo off
rem NOT TRIED ON WINDOWS. Links YOUR shapes.obj with main, cut out of target.exe, and compares the result with target.exe.
rem Run from the kit's folder: example\relink.bat     PYTHON: a Python 3 that has capstone (default python)
rem PROJECT: the project file (default project.json; project55.json for Borland C++ 5.5.1)
setlocal
if "%PROJECT%"=="" set PROJECT=project.json
if "%PYTHON%"=="" set PYTHON=python
"%PYTHON%" -I "%~dp0..\tools\relink.py" "%~dp0%PROJECT%" --ilink ilink32 --out "%~dp0out\relink"
