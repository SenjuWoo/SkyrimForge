@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PSModulePath="
rem Dry run unless -Apply is passed. The uninstaller deletes this file only after cmd has read
rem the exit line below; SKYRIM_FORGE_UNINSTALL_LAUNCHER tells it which file to defer.
set "SKYRIM_FORGE_UNINSTALL_LAUNCHER=%~f0"
powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Uninstall-Forge.ps1" %*
exit /b %ERRORLEVEL%
