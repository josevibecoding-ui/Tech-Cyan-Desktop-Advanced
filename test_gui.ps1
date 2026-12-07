$proc = Start-Process -FilePath ".\dist\TechCyanDesktopAdvanced\tech-cyan.exe" -PassThru
Start-Sleep 8
$proc | Select-Object Id, ProcessName, MainWindowTitle
if ($proc -ne $null) { Stop-Process -Id $proc.Id -Force }