param()
$ErrorActionPreference='Stop'
$projectRoot=Split-Path $PSScriptRoot -Parent
Push-Location $projectRoot
try {
    . (Join-Path $PSScriptRoot 'runtime.ps1')
    $env:PYTHONIOENCODING='utf-8'
    [Console]::OutputEncoding=New-Object System.Text.UTF8Encoding
    if (-not (Test-Path -LiteralPath 'BUNDLE_MANIFEST.json' -PathType Leaf) -or (Test-Path -LiteralPath '.git')) {
        throw 'Source checkout. Use Git to update it. Files were not changed.'
    }
    $arguments=@('-B','-m','guardian.update_install')
    if (-not (Test-Path -LiteralPath '.local\service-endpoint.json' -PathType Leaf)) {
        Write-Host '请选择原来使用的 AI Guardian 安装目录。新用户请关闭此窗口并双击 Install.cmd。'
        Add-Type -AssemblyName System.Windows.Forms
        $dialog=New-Object System.Windows.Forms.FolderBrowserDialog
        try {
            $dialog.Description='选择旧版安装目录（包含 Guardian.vbs），更新后继续使用这个目录。'
            $dialog.ShowNewFolderButton=$false
            if($dialog.ShowDialog() -ne 'OK') { exit 0 }
            $arguments+=@('--previous',$dialog.SelectedPath)
        } finally { $dialog.Dispose() }
    }
    $pythonExe=Get-GuardianPython -ProjectRoot $projectRoot
    & $pythonExe @arguments
    exit $LASTEXITCODE
} finally { Pop-Location }
