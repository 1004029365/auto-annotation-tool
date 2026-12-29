. (Join-Path $PSScriptRoot 'common.ps1')

try {
    Assert-Frontend
    Assert-LocalPortAvailable $FrontendPort
    Write-Host "[frontend] http://127.0.0.1:$FrontendPort/"
    Push-Location -LiteralPath $FrontendPath
    try {
        Invoke-ProjectCommand 'npm.cmd' @('run', 'dev')
    }
    finally {
        Pop-Location
    }
}
catch {
    [Console]::Error.WriteLine($_)
    exit 1
}
