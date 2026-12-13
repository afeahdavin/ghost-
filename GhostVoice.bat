@echo off
chcp 65001 >nul
cd /d E:\ghost
title Ghost Voice
if /I "%~1"=="silent" set "GHOST_SILENT_BOOT=1"
"C:\Python314\python.exe" "E:\ghost\voice.py"
