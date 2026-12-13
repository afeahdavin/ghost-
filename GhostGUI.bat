@echo off
rem GHOST Neural Command Center - chromeless launcher.
rem Double-click this (or shortcut it with ghost.ico) to open the GUI in its own
rem window with no tabs / no address bar. Starts the bridge hidden if it is down.
if /i "%~1"=="hidden" goto run
powershell -NoProfile -WindowStyle Hidden -Command "Start-Process -FilePath '%~f0' -ArgumentList 'hidden' -WindowStyle Hidden"
exit /b
:run
powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "E:\ghost\tools\ghost_gui_launch.ps1"
exit /b
