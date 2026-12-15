@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (echo Forge is not installed. Run START-HERE.bat.& exit /b 1)
rem No empty entry ("root;"): Python reads it as the working directory, undoing -P.
if defined PYTHONPATH (set "PYTHONPATH=%~dp0;%PYTHONPATH%") else set "PYTHONPATH=%~dp0"
"%PY%" -P -m skyrim_forge %*
