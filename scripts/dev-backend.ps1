param([switch]$NoReload)

. (Join-Path $PSScriptRoot 'common.ps1')

try {
    Assert-Venv
    Assert-LocalPortAvailable $BackendPort
    Write-Host "[backend] http://127.0.0.1:$BackendPort/docs"
    Push-Location -LiteralPath $BackendPath
    try {
        $serverArguments = @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$BackendPort")
        if (-not $NoReload) {
            $serverArguments += '--reload'
        }
        Invoke-ProjectCommand $VenvPython $serverArguments
    }
    finally {
        Pop-Location
    }
}
catch {
    [Console]::Error.WriteLine($_)
    exit 1
}
