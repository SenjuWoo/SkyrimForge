@echo off
rem Skyrim Forge command shim. Runs the CLI that lives beside this file, so
rem "forge doctor" works without activating the virtual environment or editing PATH.
setlocal EnableExtensions DisableDelayedExpansion
set "FORGE_ROOT=%~dp0"
rem Put the install root on the child's import path; the caller's working directory stays intact.
rem Never leave an empty entry ("root;"): Python reads it as the working directory, undoing -P.
if defined PYTHONPATH (set "PYTHONPATH=%FORGE_ROOT%;%PYTHONPATH%") else set "PYTHONPATH=%FORGE_ROOT%"
rem -P: never import a skyrim_forge package that happens to sit in the caller's working directory.
if exist "%FORGE_ROOT%.venv\Scripts\python.exe" (
  "%FORGE_ROOT%.venv\Scripts\python.exe" -P -m skyrim_forge %*
) else (
  python -P -m skyrim_forge %*
)
exit /b %ERRORLEVEL%
