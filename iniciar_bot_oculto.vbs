Set objShell = CreateObject("WScript.Shell")
Set objFSO = CreateObject("Scripting.FileSystemObject")

' Obtener la ruta del script actual
strScriptPath = objFSO.GetParentFolderName(WScript.ScriptFullName)

' Ruta del bot
strBotPath = strScriptPath & "\telegram_audit_bot.py"

' Ejecutar Python sin mostrar la ventana
objShell.Run "python """ & strBotPath & """", 0, False

' Opcional: Enviar notificación de inicio
Set objShell = CreateObject("WScript.Shell")
objShell.Popup "Bot de Auditoría iniciado exitosamente", 3, "✅ Bot Activo", 64
