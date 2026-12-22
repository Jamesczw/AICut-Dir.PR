Option Explicit
Dim sh, launcher, profile
Set sh = CreateObject("WScript.Shell")
profile = sh.Environment("PROCESS")("CODEX_HOME")
If Len(profile) = 0 Then profile = sh.ExpandEnvironmentStrings("%USERPROFILE%") & "\.codex"
launcher = profile & "\skills\ai-cut-director\bridge\runtime.cmd"
sh.Run Chr(34) & launcher & Chr(34) & " --check", 0, False
