. (Join-Path $PSScriptRoot 'common.ps1')

# Job ownership gives us a fixed set of child services to clean up.
$serverJobs = @()
try {
    Assert-Venv
    Assert-Frontend
    Assert-LocalPortAvailable $BackendPort
    Assert-LocalPortAvailable $FrontendPort

    foreach ($service in @('backend', 'frontend')) {
        $serviceScript = Join-Path $PSScriptRoot "dev-$service.ps1"
        $serverJobs += Start-Job -Name "aat-$service" -ScriptBlock {
            param([string]$ScriptPath)
            & $ScriptPath
            if ($LASTEXITCODE -ne 0) {
                throw "Development server exited with code $LASTEXITCODE"
            }
        } -ArgumentList $serviceScript
    }

    Write-Host '[dev] Both services are starting. Press Ctrl+C to stop.'
    while (@($serverJobs | Where-Object { $_.State -in @('Completed', 'Failed', 'Stopped') }).Count -eq 0) {
        Wait-Job -Job $serverJobs -Any -Timeout 1 | Out-Null
        Receive-Job -Job $serverJobs -ErrorAction Continue
    }
    Receive-Job -Job $serverJobs -ErrorAction Continue
    throw 'A development service stopped unexpectedly.'
}
catch {
    [Console]::Error.WriteLine($_)
    exit 1
}
finally {
    if ($serverJobs.Count -gt 0) {
        Stop-Job -Job $serverJobs
        Remove-Job -Job $serverJobs
    }
}
