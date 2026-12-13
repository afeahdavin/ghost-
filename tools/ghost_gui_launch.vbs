' GHOSTUP - one-click GUI launcher (flash-free).
' Runs the PowerShell launcher under wscript so no console window ever appears.
Option Explicit

Dim sh
Set sh = CreateObject("WScript.Shell")
sh.Run "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File ""E:\ghost\tools\ghost_gui_launch.ps1""", 0, False
