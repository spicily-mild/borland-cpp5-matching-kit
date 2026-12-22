@echo off
rem NOT TRIED ON WINDOWS. Links YOUR shapes.obj with main, cut out of target.exe, and compares the result with target.exe.
rem Run from the kit's folder: example\relink.bat     PYTHON: a Python 3 that has capstone (default python)
setlocal
if "%PYTHON%"=="" set PYTHON=python
"%PYTHON%" -I "%~dp0..\tools\relink.py" "%~dp0project.json" --ilink ilink32 --out "%~dp0out\relink"
