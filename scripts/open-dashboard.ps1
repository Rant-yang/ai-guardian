$ErrorActionPreference='Stop'
$projectRoot=Split-Path $PSScriptRoot -Parent
try {
    . (Join-Path $PSScriptRoot 'runtime.ps1')
    & (Join-Path $PSScriptRoot 'start-background.ps1')
    if($LASTEXITCODE -ne 0) { throw 'Guardian failed to start.' }
    $url='http://127.0.0.1:'+(Get-GuardianPort -ProjectRoot $projectRoot)
    $tokenValue=(Get-Content -LiteralPath (Join-Path $projectRoot '.local/admin-token') -Raw).Trim()
    $ticket=Invoke-RestMethod "$url/api/launch-ticket" -Method Post -Headers @{Authorization="Bearer $tokenValue"} -ContentType 'application/json' -Body '{}' -TimeoutSec 3 -MaximumRedirection 0
    Start-Process ($url+'/#connect='+$ticket.ticket)
} catch {
    . (Join-Path $PSScriptRoot 'launcher-error.ps1')
    Show-GuardianLauncherError -ProjectRoot $projectRoot -Message $_.Exception.Message
    exit 1
}
