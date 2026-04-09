param(
    [switch]$Deep,
    [switch]$ResetCache
)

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

$cleanupTargets = @(
    (Join-Path $projectRoot ".pytest_cache"),
    (Join-Path $projectRoot ".dev-processes.json"),
    (Join-Path $projectRoot "backend\.pytest_cache"),
    (Join-Path $projectRoot "backend\__pycache__"),
    (Join-Path $projectRoot "frontend\dist"),
    (Join-Path $projectRoot "frontend\.vite")
)

if ($ResetCache) {
    $cleanupTargets += (Join-Path $projectRoot ".cache")
}

if ($Deep) {
    $cleanupTargets += @(
        (Join-Path $projectRoot "backend\.venv"),
        (Join-Path $projectRoot "frontend\node_modules")
    )
}

foreach ($target in $cleanupTargets) {
    if (-not (Test-Path -LiteralPath $target)) {
        continue
    }

    $resolvedTarget = Normalize-WindowsPath $target
    if (-not $resolvedTarget.StartsWith($projectRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to remove path outside project root: $resolvedTarget"
    }

    Remove-Item -LiteralPath $resolvedTarget -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "Removed $resolvedTarget" -ForegroundColor Yellow
}

Write-Host "Workspace cleanup complete." -ForegroundColor Green
