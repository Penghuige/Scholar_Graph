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
$pidFile = Join-Path $projectRoot ".dev-processes.json"

if (-not (Test-Path $pidFile)) {
    Write-Host "No recorded dev processes found." -ForegroundColor Yellow
    exit 0
}

$processInfo = Get-Content $pidFile -Raw | ConvertFrom-Json
$trackedPids = @($processInfo.backendPid, $processInfo.frontendPid) | Where-Object { $_ }

foreach ($trackedProcessId in $trackedPids) {
    $process = Get-Process -Id $trackedProcessId -ErrorAction SilentlyContinue
    if ($null -ne $process) {
        Stop-Process -Id $trackedProcessId -Force
        Write-Host "Stopped process $trackedProcessId" -ForegroundColor Green
    }
}

Remove-Item $pidFile -Force
Write-Host "Development services cleaned up."
