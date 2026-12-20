param([ValidateRange(1,65535)][int]$Port = 8765)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$dataDir = Join-Path $projectRoot '.local'
New-Item -ItemType Directory -Path $dataDir -Force | Out-Null
. (Join-Path $PSScriptRoot 'runtime.ps1')
$automatic = -not $PSBoundParameters.ContainsKey('Port')
function Test-GuardianPortBusy {
    $listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,$Port)
    try {
        $listener.ExclusiveAddressUse=$true
        $listener.Start()
        return $false
    } catch [Net.Sockets.SocketException] {
        if($_.Exception.SocketErrorCode -notin @('AddressAlreadyInUse','AccessDenied')) { throw }
        return $true
    } finally { $listener.Stop() }
}
function Get-GuardianListener {
    # Check ownership before sending any credentials to a potentially reused port.
    $owner=Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if(@($owner).Count -ne 1 -or -not $owner) { return }
    $record=Get-CimInstance Win32_Process -Filter "ProcessId=$($owner.OwningProcess)"
    if($record.Name -match '^python(w)?\.exe$' -and $record.CommandLine -match "-m guardian\.server --port $Port(\s|$)") {
        return $record
    }
}
function Test-GuardianOwner {
    $path=Join-Path $dataDir "server-$Port.identity.json"
    $record=Get-GuardianListener
    if(-not $record) { return $false }
    # A failed/damaged stop record must not prevent reopening our running
    # checkout. This fallback is for health checks only, never termination.
    $pidPath=Join-Path $dataDir "server-$Port.pid"
    $suffix=' --data-dir "'+$dataDir+'"'
    if($record.CommandLine.TrimEnd().EndsWith($suffix,[StringComparison]::OrdinalIgnoreCase) -and
       (Test-Path -LiteralPath $pidPath -PathType Leaf) -and
       (Get-Content -LiteralPath $pidPath -Raw).Trim() -eq [string]$record.ProcessId) { return $true }
    if(-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $false }
    $identity=Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
    if($identity.schema -ne 1 -or $identity.project_root -ne $projectRoot) { return $false }
    if($identity.pid -ne $record.ProcessId -or $identity.executable -ne $record.ExecutablePath) { return $false }
    $instance=[Diagnostics.Process]::GetProcessById($record.ProcessId)
    try { return $identity.started_utc_ticks -eq $instance.StartTime.ToUniversalTime().Ticks.ToString() }
    finally { $instance.Dispose() }
}
function Test-Guardian {
    try {
        $tokenPath = Join-Path $dataDir 'access-token'
        if (-not (Test-Path -LiteralPath $tokenPath)) { return $false }
        $tokenValue = (Get-Content -LiteralPath $tokenPath -Raw).Trim()
        $health = Invoke-RestMethod "$url/api/health" -Headers @{Authorization="Bearer $tokenValue"} -TimeoutSec 2 -MaximumRedirection 0
        $script:guardianHealth = $health
        return ($health.rules -eq 'ready' -and $health.service -eq 'agent-guardian' -and $health.api_version -eq 1)
    } catch { return $false }
}
# Serialize launches for this checkout. Separate checkouts must never reuse each other's credentials.
$hasher=[Security.Cryptography.SHA256]::Create()
try { $key=([BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($projectRoot.ToLowerInvariant())))).Replace('-','') }
finally { $hasher.Dispose() }
$mutex=New-Object Threading.Mutex($false,"Local\Guardian-Launch-$key")
$locked=$false
try {
    try { $locked=$mutex.WaitOne(15000) } catch [Threading.AbandonedMutexException] { $locked=$true }
    if(-not $locked) { throw 'Another Guardian launch is still running. Wait briefly and retry.' }
    if($automatic) { $Port=Get-GuardianPort -ProjectRoot $projectRoot }
    $url="http://127.0.0.1:$Port"
    $occupied=Test-GuardianPortBusy
    if ($occupied -and (Test-GuardianOwner)) {
        if(-not (Test-Guardian)) { throw "Guardian on port $Port is not ready. Retry after it finishes starting or stopping. No process was stopped." }
        if($script:guardianHealth.status -eq 'stopping') { throw 'Guardian is draining accepted work. Wait for it to exit before starting again; no process was forced to stop.' }
        $runningRevision=$script:guardianHealth.backend_source_at_start
        if(-not $runningRevision) {
            Write-Warning 'Running Guardian has no backend revision evidence. Updates may require a restart after active actions and approvals finish. This launch did not restart it.'
        } else {
            try {
                $revisionPython=Get-GuardianPython -ProjectRoot $projectRoot
                $revisionScript=Join-Path $projectRoot 'guardian/runtime_revision.py'
                $diskRevision=(& $revisionPython $revisionScript).Trim()
                if($LASTEXITCODE -ne 0 -or $diskRevision -notmatch '^[0-9a-f]{64}$') { throw 'Revision unavailable' }
                if($diskRevision -ne $runningRevision) { Write-Warning 'Guardian backend source changed since startup. Finish active actions and approvals before restarting Guardian; this launch preserved the running service.' }
            } catch { Write-Warning 'Could not compare running Guardian with local source. No service was restarted.' }
        }
        Write-Output "Guardian already running: $url"; exit 0
    }
    if($occupied) {
        if(-not $automatic) { throw "Port $Port is occupied by a service that this checkout cannot authenticate. No process was stopped." }
        # Let Windows pick an available loopback port. Only the backend publishes it after binding.
        $fallback=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
        try {
            $fallback.Start()
            $Port=$fallback.LocalEndpoint.Port
        } finally { $fallback.Stop() }
        Write-Output "Guardian port conflict at $url. Using 127.0.0.1:$Port without stopping the other service."
        $url="http://127.0.0.1:$Port"
    }
    $pythonExe = Get-GuardianPython -ProjectRoot $projectRoot
    $process = Start-Process -FilePath $pythonExe -ArgumentList @('-m','guardian.server','--port',"$Port",'--data-dir',('"'+$dataDir+'"')) -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $dataDir "server-$Port.log") -RedirectStandardError (Join-Path $dataDir "server-$Port.error.log") -PassThru
    $null=$process.Handle
    for ($attempt=0; $attempt -lt 40; $attempt++) {
        Start-Sleep -Milliseconds 250
        $process.Refresh()
        if ($process.HasExited) { break }
        if(-not ([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() |
            Where-Object { $_.Port -eq $Port -and $_.Address.Equals([Net.IPAddress]::Loopback) })) { continue }
        $serviceRecord=Get-GuardianListener
        if(-not $serviceRecord -or ($serviceRecord.ProcessId -ne $process.Id -and $serviceRecord.ParentProcessId -ne $process.Id)) { break }
        if (Test-Guardian) {
            if ($script:guardianHealth.status -ne 'ready') { break }
            $serviceProcess=$null
            try {
                # Windows venv python.exe may be a launcher whose child owns HTTP.
                # Trust the authenticated health identity only after checking ancestry.
                $servicePid=[int]$script:guardianHealth.process_id
                if($serviceRecord.ProcessId -ne $servicePid) {
                    throw 'Authenticated service is not the launched Python process or its direct child.'
                }
                $serviceProcess=[Diagnostics.Process]::GetProcessById($servicePid)
                $null=$serviceProcess.Handle
                $identity=@{schema=1;pid=$servicePid;started_utc_ticks=$serviceProcess.StartTime.ToUniversalTime().Ticks.ToString();project_root=$projectRoot;executable=$serviceRecord.ExecutablePath;launcher_pid=$process.Id}
                $identity | ConvertTo-Json -Compress | Set-Content -Encoding UTF8 -LiteralPath (Join-Path $dataDir "server-$Port.identity.json")
                $servicePid | Set-Content -LiteralPath (Join-Path $dataDir "server-$Port.pid")
            } catch {
                if($serviceProcess) {
                    $serviceProcess.Refresh()
                    if(-not $serviceProcess.HasExited) { $serviceProcess.Kill();$serviceProcess.WaitForExit() }
                }
                $process.Refresh()
                if(-not $process.HasExited) { $process.Kill();$process.WaitForExit() }
                throw 'Guardian launch records could not be saved. The newly launched process was stopped. Check permissions in .local and retry; no other process was stopped.'
            }
            Write-Output "Guardian running independently (PID $servicePid): $url"
            exit 0
        }
    }
    $process.Refresh()
    if(-not $process.HasExited) { $process.Kill();$process.WaitForExit() }
    throw "Guardian did not become ready. Check .local/server-$Port.error.log. The unsuccessful launch was stopped; existing PID records were preserved."
} finally {
    if($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
