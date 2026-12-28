@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Bayaan AI - automatic tests
cd /d "%~dp0"
set "PYEXE=%LOCALAPPDATA%\BayaanAI\venv3\Scripts\python.exe"
if not exist "%PYEXE%" for /d %%D in ("%LOCALAPPDATA%\*") do if exist "%%D\venv311-repair-v2\Scripts\python.exe" set "PYEXE=%%D\venv311-repair-v2\Scripts\python.exe"
if not exist "%PYEXE%" for /d %%D in ("%LOCALAPPDATA%\*") do if exist "%%D\venv3\Scripts\python.exe" set "PYEXE=%%D\venv3\Scripts\python.exe"
if not exist "%PYEXE%" (
  echo Start run_windows.bat once first. It installs what the tests need.
  pause
  exit /b 1
)
"%PYEXE%" -m unittest discover -s tests -v
echo.
pause
