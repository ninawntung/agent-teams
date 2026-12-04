Option Explicit
Dim shell, fso, folder, result
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
result = shell.Run("""" & folder & "\runtime\node.exe"" """ & folder & "\logo-cli.cjs"" open", 0, True)
If result <> 0 Then MsgBox "Logo Tool could not start. Ask Logo Agent to check the application .local folder.", 48, "Logo Layout Tool"
