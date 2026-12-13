' Ghost Voice Watchdog v3 (flash-free)
' Runs under wscript.exe (GUI subsystem, no console -> never flashes a window).
'   - Voice daemon dead        -> relaunch GhostVoice.bat SILENT (no greeting/beeps) VISIBLE.
'   - Voice alive but HUNG      -> heartbeat stale > STALE secs => kill + relaunch silent, VISIBLE.
'     (Visible so the boss always sees the live HEARD / OPENCODE / GHOST transcript.)
'     STARTUP GRACE: a daemon younger than STALE is never judged hung, so the slow
'     import/warm-up window can't get a fresh process killed on a stale old heartbeat.
'     (ask_executor and warm-up pump the heartbeat, so a legit long wait never trips it.)
'   - Executor dead            -> relaunch ghost_executor.py hidden.
' Logs to E:\ghost\watchdog.log.

Option Explicit

Dim root, logPath, fs, STALE, q
root = "E:\ghost"
logPath = root & "\watchdog.log"
STALE = 150
q = Chr(34)
Set fs = CreateObject("Scripting.FileSystemObject")

Sub WLog(msg)
    Dim f
    Set f = fs.OpenTextFile(logPath, 8, True)
    f.WriteLine "[" & FormatDateTime(Now, 2) & " " & FormatDateTime(Now, 3) & "] " & msg
    f.Close
End Sub

Function ProcAgeSeconds(cimDate)
    On Error Resume Next
    Dim dtm
    ProcAgeSeconds = -1
    If IsNull(cimDate) Or Len(cimDate) = 0 Then Exit Function
    Set dtm = CreateObject("WbemScripting.SWbemDateTime")
    dtm.Value = cimDate
    ProcAgeSeconds = DateDiff("s", dtm.GetVarDate(False), Now)
    On Error GoTo 0
End Function

Dim wmi, procs, p, voiceAlive, execAlive, voicePids, voiceAge
Set wmi = GetObject("winmgmts:\\.\root\cimv2")
Set procs = wmi.ExecQuery("select ProcessId,CommandLine,CreationDate from Win32_Process where Name='python.exe' or Name='pythonw.exe'")
voiceAlive = False
execAlive = False
voicePids = ""
voiceAge = -1
For Each p In procs
    If Not IsNull(p.CommandLine) Then
        If InStr(LCase(p.CommandLine), "voice.py") > 0 Then
            voiceAlive = True
            voicePids = voicePids & " " & p.ProcessId
            voiceAge = ProcAgeSeconds(p.CreationDate)
        End If
        If InStr(LCase(p.CommandLine), "ghost_executor.py") > 0 Then
            execAlive = True
        End If
    End If
Next

Dim sh, vcmd, ecmd
Set sh = CreateObject("WScript.Shell")
vcmd = "cmd /c " & q & root & "\GhostVoice.bat" & q & " silent"
ecmd = q & "C:\Python314\pythonw.exe" & q & " " & q & root & "\tools\ghost_executor.py" & q

' --- Voice daemon ---
Dim hb, hbAge, hung
hung = False
hbAge = 0
If voiceAlive Then
    hb = root & "\voice_tmp\heartbeat.txt"
    If fs.FileExists(hb) Then
        hbAge = DateDiff("s", fs.GetFile(hb).DateLastModified, Now)
        If hbAge > STALE Then
            ' Startup grace: never kill a daemon younger than STALE.
            If voiceAge < 0 Or voiceAge >= STALE Then hung = True
        End If
    End If
End If

If Not voiceAlive Then
    sh.Run vcmd, 1, False
    WLog "Voice dead -> relaunched (silent boot, visible window)"
ElseIf hung Then
    Dim tp, killSet
    Set killSet = wmi.ExecQuery("select ProcessId from Win32_Process where Name='python.exe' and CommandLine like '%voice.py%'")
    For Each tp In killSet
        tp.Terminate
    Next
    WLog "Voice HUNG (heartbeat " & hbAge & "s, age " & voiceAge & "s) -> killed" & voicePids & ", relaunching silent, visible"
    WScript.Sleep 1500
    sh.Run vcmd, 1, False
End If

' --- Executor (decoupled hands) ---
If Not execAlive Then
    sh.Run ecmd, 0, False
    WLog "Executor dead -> relaunched (hidden)"
End If

WScript.Quit
