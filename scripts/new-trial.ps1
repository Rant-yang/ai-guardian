param([switch]$NoOpen)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
. (Join-Path $PSScriptRoot 'runtime.ps1')
$python=Get-GuardianPython -ProjectRoot $root
# Use the same encoding for Python output and Windows PowerShell's pipe reader.
[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
$page=& $python -I -X utf8 (Join-Path $root 'trial\practice.py')
if($LASTEXITCODE -ne 0 -or -not $page -or -not (Test-Path -LiteralPath $page -PathType Leaf)) {
    throw 'Practice guide could not be created.'
}
Write-Output $page
if(-not $NoOpen) {
    try { Start-Process -FilePath $page }
    catch {
        Write-Warning 'Open the guide above in a browser, or open prompts.txt beside it.'
        throw
    }
}
