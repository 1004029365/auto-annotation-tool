. (Join-Path $PSScriptRoot 'common.ps1')

try {
    Assert-Venv
    Assert-Frontend
    Write-Host '[lint] Ruff'
    Push-Location -LiteralPath $BackendPath
    try {
        Invoke-ProjectCommand $VenvPython @('-m', 'ruff', 'check', '.')
        Invoke-ProjectCommand $VenvPython @('-m', 'ruff', 'format', '--check', '.')
    }
    finally {
        Pop-Location
    }
    Write-Host '[lint] ESLint and Prettier'
    Invoke-ProjectCommand 'npm.cmd' @('--prefix', $FrontendPath, 'run', 'lint')
    Invoke-ProjectCommand 'npm.cmd' @('--prefix', $FrontendPath, 'run', 'format:check')
}
catch {
    [Console]::Error.WriteLine($_)
    exit 1
}
