Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Normalize-WindowsPath {
    param([string]$Path)

    $resolved = (Resolve-Path -LiteralPath $Path).ProviderPath
    if ($resolved.StartsWith("\\?\")) {
        return $resolved.Substring(4)
    }
    return $resolved
}

$scriptsDir = Normalize-WindowsPath $PSScriptRoot
$projectRoot = Split-Path -Parent $scriptsDir
$backendDir = Join-Path $projectRoot "backend"
$frontendDir = Join-Path $projectRoot "frontend"
$venvDir = Join-Path $backendDir ".venv"
$venvPython = Join-Path $venvDir "Scripts\python.exe"
$pidFile = Join-Path $projectRoot ".dev-processes.json"
$backendPort = 8010
$frontendPort = 5173

function Stop-RecordedDevProcesses {
    if (-not (Test-Path $pidFile)) {
        return
    }

    try {
        $processInfo = Get-Content $pidFile -Raw | ConvertFrom-Json
        $trackedPids = @($processInfo.backendPid, $processInfo.frontendPid) | Where-Object { $_ }
        foreach ($trackedProcessId in $trackedPids) {
            $process = Get-Process -Id $trackedProcessId -ErrorAction SilentlyContinue
            if ($null -ne $process) {
                Stop-Process -Id $trackedProcessId -Force
                Write-Host "Stopped recorded dev process $trackedProcessId" -ForegroundColor Yellow
            }
        }
    }
    finally {
        Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
    }
}

function Stop-PortListeners {
    param([int[]]$Ports)

    $lines = netstat -ano | Select-String "LISTENING"
    foreach ($port in $Ports) {
        $matchingLines = $lines | Where-Object { $_.Line -match (":{0}\s" -f $port) }
        foreach ($line in $matchingLines) {
            $parts = ($line -split "\s+") | Where-Object { $_ }
            $owningProcessId = $parts[-1]
            if (-not $owningProcessId) {
                continue
            }
            $process = Get-Process -Id $owningProcessId -ErrorAction SilentlyContinue
            if ($null -eq $process) {
                continue
            }
            if ($process.ProcessName -in @("python", "node")) {
                Stop-Process -Id $owningProcessId -Force
                Write-Host "Stopped stale $($process.ProcessName) process $owningProcessId on port $port" -ForegroundColor Yellow
            }
        }
    }
}

function Assert-Command {
    param([string]$Name)

    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Missing command: $Name"
    }
}

function Ensure-BackendReady {
    Assert-Command "python"

    if (-not (Test-Path $venvPython)) {
        Write-Host "[backend] Creating virtual environment..." -ForegroundColor Cyan
        & python -m venv $venvDir
    }

    $checkScript = "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('fastapi') else 1)"
    & $venvPython -c $checkScript
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[backend] Installing Python dependencies..." -ForegroundColor Cyan
        & $venvPython -m pip install --disable-pip-version-check -r (Join-Path $backendDir "requirements.txt")
        if ($LASTEXITCODE -ne 0) {
            throw "Backend dependency install failed."
        }
    }
}

function Ensure-FrontendReady {
    Assert-Command "npm"

    $nodeModulesDir = Join-Path $frontendDir "node_modules"
    if (-not (Test-Path $nodeModulesDir)) {
        Write-Host "[frontend] Installing Node dependencies..." -ForegroundColor Cyan
        Push-Location $frontendDir
        try {
            & npm install
            if ($LASTEXITCODE -ne 0) {
                throw "Frontend dependency install failed."
            }
        }
        finally {
            Pop-Location
        }
    }
}

function Start-DevWindow {
    param(
        [string]$Title,
        [string]$WorkingDirectory,
        [string]$Command
    )

    $safeTitle = $Title.Replace("'", "''")
    $safeDirectory = $WorkingDirectory.Replace("'", "''")
    $fullCommand = @(
        "`$Host.UI.RawUI.WindowTitle = '$safeTitle'"
        "Set-Location '$safeDirectory'"
        $Command
    ) -join "`r`n"

    Start-Process powershell `
        -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $fullCommand) `
        -WorkingDirectory $WorkingDirectory `
        -PassThru
}

Ensure-BackendReady
Ensure-FrontendReady

Stop-RecordedDevProcesses
Stop-PortListeners -Ports @($backendPort, $frontendPort)

$safePython = $venvPython.Replace("'", "''")
$backendCommand = "& '$safePython' -m uvicorn app.main:app --reload --host 0.0.0.0 --port $backendPort"
$frontendCommand = "npm run dev -- --host 0.0.0.0 --port $frontendPort"

$backendProcess = Start-DevWindow -Title "Scholar Graph Backend" -WorkingDirectory $backendDir -Command $backendCommand
$frontendProcess = Start-DevWindow -Title "Scholar Graph Frontend" -WorkingDirectory $frontendDir -Command $frontendCommand

@{
    backendPid = $backendProcess.Id
    frontendPid = $frontendProcess.Id
    startedAt = (Get-Date).ToString("s")
} | ConvertTo-Json | Set-Content -Path $pidFile -Encoding UTF8

Write-Host ""
Write-Host "Development environment started." -ForegroundColor Green
Write-Host "  Backend:  http://localhost:$backendPort"
Write-Host "  Frontend: http://localhost:$frontendPort"
Write-Host ""
Write-Host "Stop services with: .\stop-dev.cmd"
