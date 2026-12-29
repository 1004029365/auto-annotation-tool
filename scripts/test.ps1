. (Join-Path $PSScriptRoot 'common.ps1')

try {
    Assert-Venv
    Assert-Frontend
    Write-Host '[test] Pytest'
    Push-Location -LiteralPath $BackendPath
    try {
        Invoke-ProjectCommand $VenvPython @('-m', 'pytest')
    }
    finally {
        Pop-Location
    }
    Write-Host '[test] Vue TypeScript'
    Invoke-ProjectCommand 'npm.cmd' @('--prefix', $FrontendPath, 'run', 'type-check')
}
catch {
    [Console]::Error.WriteLine($_)
    exit 1
}
