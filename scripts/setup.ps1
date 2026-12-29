param([string]$PythonPath)

. (Join-Path $PSScriptRoot 'common.ps1')

try {
    Write-Host '[setup] Checking Python 3.11, Node.js and npm'
    if ($PythonPath) {
        $pythonCommand = (Get-Command $PythonPath -CommandType Application).Source
        $pythonSelection = @()
    }
    elseif (Test-Path -LiteralPath $VenvPython -PathType Leaf) {
        $pythonCommand = $VenvPython
        $pythonSelection = @()
    }
    else {
        $launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue
        if ($launcher) {
            $pythonCommand = $launcher.Source
            $pythonSelection = @('-3.11')
        }
        else {
            $pythonCommand = (Get-Command python.exe -CommandType Application).Source
            $pythonSelection = @()
        }
    }

    $versionCheck = 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 11) else ''Python 3.11 required'')'
    try {
        Invoke-ProjectCommand $pythonCommand ($pythonSelection + @('-c', $versionCheck))
    }
    catch {
        throw "Python 3.11 is required. Pass -PythonPath with a Python 3.11 executable. $_"
    }

    $nodeVersion = [version]((Invoke-ProjectCommand 'node.exe' @('--version')).TrimStart('v'))
    if (($nodeVersion.Major -ne 22 -or $nodeVersion.Minor -lt 13) -and $nodeVersion.Major -ne 24) {
        throw "Use Node.js 22.13+ (22.x) or 24.x; found $nodeVersion."
    }
    $npmVersion = Invoke-ProjectCommand 'npm.cmd' @('--version')
    if ([int]($npmVersion.Split('.')[0]) -lt 10) {
        throw "Use npm 10 or newer; found $npmVersion."
    }

    if (-not (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
        Write-Host '[setup] Creating backend/.venv'
        Invoke-ProjectCommand $pythonCommand ($pythonSelection + @('-m', 'venv', (Join-Path $BackendPath '.venv')))
    }
    Invoke-ProjectCommand $VenvPython @('-c', $versionCheck)

    Write-Host '[setup] Installing and checking locked Python dependencies'
    Push-Location -LiteralPath $BackendPath
    try {
        Invoke-ProjectCommand $VenvPython @('-m', 'pip', 'install', '--disable-pip-version-check', '-r', 'requirements-dev.txt')
        Invoke-ProjectCommand $VenvPython @('-m', 'pip', 'check')
        Invoke-ProjectCommand $VenvPython @('-m', 'app.cli', 'system-info')
        Invoke-ProjectCommand $VenvPython @('-m', 'app.cli', 'check-config')
    }
    finally {
        Pop-Location
    }

    Push-Location -LiteralPath $FrontendPath
    try {
        $dependencySignature = (Get-FileHash -LiteralPath 'package.json', 'package-lock.json').Hash -join ':'
        $signaturePath = Join-Path $FrontendPath 'node_modules\.aat-dependencies'
        if ((Test-Path -LiteralPath $signaturePath -PathType Leaf) -and
            ([IO.File]::ReadAllText($signaturePath) -eq $dependencySignature)) {
            Write-Host '[setup] Checking existing frontend dependencies'
            Invoke-ProjectCommand 'npm.cmd' @('ls', '--depth=0')
        }
        else {
            Write-Host '[setup] Installing frontend dependencies from package-lock.json'
            Invoke-ProjectCommand 'npm.cmd' @('ci', '--no-audit', '--no-fund')
            [IO.File]::WriteAllText($signaturePath, $dependencySignature)
        }
    }
    finally {
        Pop-Location
    }

    foreach ($directory in @('templates', 'images', 'outputs', 'debug', 'database')) {
        [void][IO.Directory]::CreateDirectory((Join-Path $ProjectRoot "data\$directory"))
    }
    Write-Host '[setup] Complete'
}
catch {
    [Console]::Error.WriteLine($_)
    exit 1
}
