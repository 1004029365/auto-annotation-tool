. (Join-Path $PSScriptRoot 'common.ps1')

try {
    Assert-Venv
    Assert-Frontend
    Write-Host '[build] Checking backend dependencies, app import and algorithm configuration'
    Push-Location -LiteralPath $BackendPath
    try {
        Invoke-ProjectCommand $VenvPython @('-m', 'pip', 'check')
        Invoke-ProjectCommand $VenvPython @('-c', 'from app.main import app; app.openapi()')
        Invoke-ProjectCommand $VenvPython @('-m', 'app.cli', 'check-config')
    }
    finally {
        Pop-Location
    }
    Write-Host '[build] Vue production build'
    Invoke-ProjectCommand 'npm.cmd' @('--prefix', $FrontendPath, 'run', 'build')
}
catch {
    [Console]::Error.WriteLine($_)
    exit 1
}
