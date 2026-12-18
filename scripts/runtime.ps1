function Get-GuardianPort {
    param([string]$ProjectRoot)
    $path=Join-Path $ProjectRoot '.local/service-endpoint.json'
    if(-not (Test-Path -LiteralPath $path)) { return 8765 }
    $file=Get-Item -LiteralPath $path
    if($file.Length -gt 4096 -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Invalid Guardian endpoint file.' }
    $data=Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
    if($data -is [array] -or ($data.version -isnot [int] -and $data.version -isnot [long]) -or $data.version -ne 1 -or
       $data.host -isnot [string] -or $data.host -ne '127.0.0.1' -or
       ($data.port -isnot [int] -and $data.port -isnot [long]) -or $data.port -lt 1 -or $data.port -gt 65535) {
        throw 'Invalid Guardian endpoint descriptor. No connection attempted.'
    }
    return [int]$data.port
}

function Get-GuardianPython {
    param([string]$ProjectRoot,[switch]$AllowRepair)
    $managed = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
    foreach($relative in @('.venv','.venv\Scripts','.venv\Scripts\python.exe')) {
        $path=Join-Path $ProjectRoot $relative
        if((Test-Path -LiteralPath $path) -and ((Get-Item -LiteralPath $path).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Refusing a linked project Python environment. Use a regular project-local .venv.'
        }
    }
    if (Test-Path -LiteralPath $managed -PathType Leaf) {
        try {
            & $managed -c 'import sys; sys.exit(0 if (3,11) <= sys.version_info < (3,14) else 1)'
            if($LASTEXITCODE -eq 0) { return $managed }
        } catch { }
        if(-not $AllowRepair) { throw 'Project Python runtime is unavailable or outside supported 3.11-3.13 range. Run setup.ps1 to repair it.' }
    }
    foreach($command in @(Get-Command python.exe -All -ErrorAction SilentlyContinue)) {
        $candidate=$command.Source
        if(-not $candidate -or $candidate -eq $managed) { continue }
        try {
            & $candidate -c 'import sys; sys.exit(0 if (3,11) <= sys.version_info < (3,14) else 1)'
            if($LASTEXITCODE -eq 0) { return $candidate }
        } catch { }
    }
    # Listing installed runtimes does not request a missing version or trigger installation.
    foreach($launcher in @(Get-Command py.exe -All -ErrorAction SilentlyContinue)) {
        if(-not $launcher.Source) { continue }
        try {
            $installed=@(& $launcher.Source -0p 2>$null)
            if($LASTEXITCODE -ne 0) { continue }
            foreach($line in $installed) {
                if([string]$line -notmatch '^\s*-(?:V:)?3\.(?:11|12|13)(?:-64)?\s+\*?\s*(?<runtime>[A-Za-z]:\\.+\.exe)\s*$') { continue }
                $candidate=$Matches['runtime'].Trim()
                if($candidate -eq $managed -or -not (Test-Path -LiteralPath $candidate -PathType Leaf)) { continue }
                & $candidate -c 'import sys; sys.exit(0 if (3,11) <= sys.version_info < (3,14) else 1)'
                if($LASTEXITCODE -eq 0) { return $candidate }
            }
        } catch { }
    }
    throw 'A working Python 3.11-3.13 was not found on PATH or in Python Launcher registrations. Install a supported Python, then rerun setup.ps1. Existing files were preserved.'
}
