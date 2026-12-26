Option Explicit
Dim sh, fs, f, cfg, py, entry, q
Set sh = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
cfg = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\AIcutDirector\runtime.txt"
Set f = fs.OpenTextFile(cfg, 1, False, -1)
py = f.ReadLine
entry = f.ReadLine
f.Close
If LCase(fs.GetFileName(entry)) <> "start_review.py" Then WScript.Quit 1
If LCase(fs.GetFileName(py)) <> "python.exe" Then WScript.Quit 1
q = Chr(34)
If fs.FileExists(py) Then
 sh.Run q & py & q & " -B " & q & entry & q & " --check", 0, False
Else
 sh.Run q & fs.GetParentFolderName(entry) & "\runtime.cmd" & q & " --check", 0, False
End If
