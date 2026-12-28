@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Bayaan AI
cd /d "%~dp0"
if not exist "requirements.txt" goto not_extracted
if not exist "backend\server.py" goto not_extracted
if not defined LOCALAPPDATA goto no_folder

rem ---- The Python packages live outside the project folder, so the project stays small.
rem ---- If an earlier version of this project has installed them already, they are used again.
set "ENV_ROOT=%LOCALAPPDATA%\BayaanAI"
set "PYEXE="
call :env "%ENV_ROOT%\venv3\Scripts\python.exe"
if defined PYEXE goto packages
for /d %%D in ("%LOCALAPPDATA%\*") do (
  if exist "%%D\venv311-repair-v2\Scripts\python.exe" call :env "%%D\venv311-repair-v2\Scripts\python.exe"
  if exist "%%D\venv3\Scripts\python.exe" call :env "%%D\venv3\Scripts\python.exe"
)
if defined PYEXE goto packages

echo First start on this computer: preparing Python.
set "BASEPY="
call :try "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
call :try "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
call :try "%ProgramFiles%\Python311\python.exe"
call :try "%ProgramFiles%\Python312\python.exe"
for /f "delims=" %%P in ('where python 2^>nul') do call :try "%%P"
if defined BASEPY goto make_env
for /f "delims=" %%P in ('py -3.11 -c "import sys;print(sys.executable)" 2^>nul') do call :try "%%P"
for /f "delims=" %%P in ('py -3.12 -c "import sys;print(sys.executable)" 2^>nul') do call :try "%%P"
if not defined BASEPY goto no_python
:make_env
echo Using "%BASEPY%"
if not exist "%ENV_ROOT%\" mkdir "%ENV_ROOT%"
"%BASEPY%" -m venv "%ENV_ROOT%\venv3"
set "PYEXE=%ENV_ROOT%\venv3\Scripts\python.exe"
if errorlevel 1 goto failed

:packages
echo Checking the packages. This takes a few seconds.
"%PYEXE%" -c "import torch, mediapipe, cv2, numpy, fastapi, uvicorn, websockets" >nul 2>nul
if not errorlevel 1 goto extras
echo Installing the packages Bayaan AI needs. This happens once and needs internet.
"%PYEXE%" -m pip install --disable-pip-version-check --retries 10 --timeout 60 -r requirements.txt
if errorlevel 1 goto failed
:extras
"%PYEXE%" -c "import piper_tts, anthropic, httpx" >nul 2>nul
if not errorlevel 1 goto start
echo Installing the extras: Urdu voice and AI help.
"%PYEXE%" -m pip install --disable-pip-version-check --retries 10 --timeout 60 -r requirements.txt -r requirements-extra.txt
if errorlevel 1 echo The extras could not be installed now. Bayaan AI starts without them and tries again next time.

:start
echo.
"%PYEXE%" -m backend.launch
if errorlevel 1 goto failed
echo.
pause
exit /b 0

:not_extracted
echo The project files are not next to this file.
echo Right-click the zip, choose Extract All, and run run_windows.bat from the extracted folder.
pause
exit /b 1
:no_folder
echo Windows did not report your user folder (LOCALAPPDATA). Restart the computer and try again.
pause
exit /b 1
:no_python
echo Python 3.11 or 3.12 (64-bit) was not found on this computer.
echo Install Python 3.11 from https://www.python.org/downloads/release/python-3119/ and run this file again.
pause
exit /b 1
:failed
echo.
echo Bayaan AI could not start. The message above says why.
pause
exit /b 1

:env
if defined PYEXE exit /b 0
if not exist "%~1" exit /b 0
"%~1" -c "import sys" >nul 2>nul || exit /b 0
if /i "%~1"=="%ENV_ROOT%\venv3\Scripts\python.exe" goto env_found
"%~1" -c "import sys; from importlib.util import find_spec as f; sys.exit(not all(map(f, ('torch', 'mediapipe', 'cv2', 'fastapi'))))" >nul 2>nul || exit /b 0
:env_found
set "PYEXE=%~1"
exit /b 0

:try
if defined BASEPY exit /b 0
if not exist "%~1" exit /b 0
echo "%~1" | findstr /i "WindowsApps" >nul && exit /b 0
"%~1" -c "import sys, struct, venv; assert sys.version_info[:2] in ((3,11),(3,12)) and struct.calcsize('P') == 8" >nul 2>nul || exit /b 0
set "BASEPY=%~1"
exit /b 0
