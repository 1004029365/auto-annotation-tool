$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendPath = Join-Path $ProjectRoot 'backend'
$FrontendPath = Join-Path $ProjectRoot 'frontend'
$VenvPython = Join-Path $BackendPath '.venv\Scripts\python.exe'
$BackendPort = 8000
$FrontendPort = 5173

function Invoke-ProjectCommand {
    param([string]$FilePath, [string[]]$Arguments = @())
    & $FilePath @Arguments
    $commandExit = $LASTEXITCODE
    if ($commandExit -ne 0) {
        throw ('Command failed ({0}): {1} {2}' -f $commandExit, $FilePath, ($Arguments -join ' '))
    }
}

function Assert-Venv {
    if (-not (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
        throw 'Run scripts/setup.ps1 first to create backend/.venv.'
    }
}

function Assert-Frontend {
    if (-not (Test-Path -LiteralPath (Join-Path $FrontendPath 'node_modules\.bin\vite.cmd'))) {
        throw 'Run scripts/setup.ps1 first to install frontend dependencies.'
    }
}

function Assert-LocalPortAvailable([int]$Port) {
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $Port)
    try {
        $listener.ExclusiveAddressUse = $true
        $listener.Start()
    }
    catch [Net.Sockets.SocketException] {
        throw "Cannot bind 127.0.0.1:${Port}; check if another process is using the port."
    }
    finally {
        $listener.Stop()
    }
}
