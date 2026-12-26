' Huya live monitor - silent launcher
' Waits for the project folder (D: may not be ready right after boot),
' then waits until the network can reach Huya, then starts the monitor.
' Never shows an error dialog - everything goes to logs\startup.log

Dim fso, sh, here, py, i, c
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")

here = fso.GetParentFolderName(WScript.ScriptFullName)
If Not fso.FileExists(here & "\huya_monitor.py") Then
    here = "D:\WorkBuddy\workspace\huya-monitor"
End If

' ---------- helpers ----------
Sub LogMsg(m)
    On Error Resume Next
    Dim ts
    Set ts = fso.OpenTextFile(here & "\logs\startup.log", 8, True)
    ts.WriteLine Now & "  " & m
    ts.Close
End Sub

Function NetsOk()
    Dim http
    NetsOk = False
    On Error Resume Next
    Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
    If Err.Number <> 0 Then
        Err.Clear
        Set http = CreateObject("MSXML2.XMLHTTP")
    End If
    If Err.Number <> 0 Then
        Err.Clear
        Exit Function
    End If
    http.setTimeouts 4000, 4000, 6000, 6000
    Err.Clear
    http.Open "GET", "https://mp.huya.com/cache.php?m=Live&do=profileRoom&roomid=10188", False
    http.Send
    If Err.Number = 0 Then
        If http.Status > 0 Then NetsOk = True
    End If
    Err.Clear
    On Error GoTo 0
End Function

' ---------- 1. wait for the script file (max 180s) ----------
i = 0
Do While Not fso.FileExists(here & "\huya_monitor.py")
    If i >= 60 Then
        LogMsg "ABORT: huya_monitor.py not found under " & here & " after 180s"
        WScript.Quit 1
    End If
    WScript.Sleep 3000
    i = i + 1
Loop
LogMsg "launcher start, project ready after " & (i * 3) & "s, here=" & here

' ---------- 2. locate python ----------
py = ""
Dim cands
cands = Array( _
    "C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\pythonw.exe", _
    "C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe", _
    "D:\python3\pythonw.exe", _
    "D:\python3\python.exe", _
    "C:\Python313\pythonw.exe")
For Each c In cands
    If fso.FileExists(c) Then
        py = c
        Exit For
    End If
Next

If py = "" Then
    LogMsg "ABORT: no python interpreter found"
    WScript.Quit 1
End If

' ---------- 3. wait for network (max 300s) ----------
i = 0
Do While Not NetsOk()
    If i >= 60 Then
        LogMsg "network still unreachable after 300s - starting anyway"
        Exit Do
    End If
    WScript.Sleep 5000
    i = i + 1
Loop
If i < 60 Then LogMsg "network ready after " & (i * 5) & "s"

' ---------- 4. start monitor ----------
On Error Resume Next
sh.CurrentDirectory = here
sh.Run """" & py & """ """ & here & "\huya_monitor.py""", 0, False
If Err.Number <> 0 Then
    LogMsg "ABORT: failed to start python - " & Err.Description
    Err.Clear
Else
    LogMsg "monitor started with " & py
End If
On Error GoTo 0
