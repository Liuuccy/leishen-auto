Set fso = CreateObject("Scripting.FileSystemObject")
Set WshShell = CreateObject("WScript.Shell")

' 获取 VBS 所在目录
vbsPath = WScript.ScriptFullName
scriptDir = fso.GetParentFolderName(vbsPath)
batPath = fso.BuildPath(scriptDir, "launcher.bat")

WshShell.Run """" & batPath & """", 0, False