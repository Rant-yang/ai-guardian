function Show-GuardianLauncherError {
    param([string]$ProjectRoot,[string]$Message)
    $directory=Join-Path $ProjectRoot '.local'
    $logged=$false
    try {
        if(Test-Path -LiteralPath $directory) {
            if((Get-Item -LiteralPath $directory).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked log directory.' }
        } else { $null=New-Item -ItemType Directory -Path $directory }
        $log=Join-Path $directory 'launcher-error.log'
        if((Test-Path -LiteralPath $log) -and ((Get-Item -LiteralPath $log).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Linked log file.' }
        $Message | Set-Content -LiteralPath $log -Encoding UTF8 -ErrorAction Stop
        $logged=$true
    } catch { }
    $help='Guardian could not start. Run Install.cmd to check or repair the installation, then try Guardian.vbs again.'
    if($logged) { $help+=' Details: '+(Join-Path $directory 'launcher-error.log') }
    else { $help+=' The error log could not be saved. Check project folder permissions.' }
    try {
        $popup=New-Object -ComObject WScript.Shell
        $null=$popup.Popup($help,0,'Guardian',16)
    } catch { Write-Warning $help }
}
