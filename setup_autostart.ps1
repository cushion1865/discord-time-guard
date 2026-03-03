# setup_autostart.ps1
# Run this script as Administrator in PowerShell

$TaskName   = "DiscordGuard"
$ScriptPath = Join-Path $PSScriptRoot "discord_guard.py"

$PythonExe  = (Get-Command python -ErrorAction Stop).Path
$PythonwExe = $PythonExe -replace "python\.exe$", "pythonw.exe"

if (-not (Test-Path $PythonwExe)) {
    $PythonwExe = $PythonExe
}

Write-Host "pythonw : $PythonwExe"
Write-Host "script  : $ScriptPath"

if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "Removed existing task: $TaskName"
}

$Action   = New-ScheduledTaskAction -Execute $PythonwExe -Argument "`"$ScriptPath`""
$Trigger  = New-ScheduledTaskTrigger -AtLogOn
$Settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Hours 0) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1)

$Principal = New-ScheduledTaskPrincipal `
    -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) `
    -RunLevel Highest

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Principal $Principal `
    -Description "Discord guard script" | Out-Null

Write-Host ""
Write-Host "[OK] Task '$TaskName' registered. It will auto-start on next logon."
Write-Host ""
Write-Host "Start now? (y/n)"
$ans = Read-Host
if ($ans -eq "y") {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "DiscordGuard started."
}
