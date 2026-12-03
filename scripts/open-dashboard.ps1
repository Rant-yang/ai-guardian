$ErrorActionPreference='Stop'
$projectRoot=Split-Path $PSScriptRoot -Parent
try {
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'start-background.ps1')
    if($LASTEXITCODE -ne 0) { throw 'Guardian failed to start.' }
    $tokenValue=(Get-Content -LiteralPath (Join-Path $projectRoot '.local/admin-token') -Raw).Trim()
    $ticket=Invoke-RestMethod 'http://127.0.0.1:8765/api/launch-ticket' -Method Post -Headers @{Authorization="Bearer $tokenValue"} -ContentType 'application/json' -Body '{}' -TimeoutSec 3
    Start-Process ('http://127.0.0.1:8765/#connect='+$ticket.ticket)
} catch {
    . (Join-Path $PSScriptRoot 'launcher-error.ps1')
    Show-GuardianLauncherError -ProjectRoot $projectRoot -Message $_.Exception.Message
    exit 1
}
