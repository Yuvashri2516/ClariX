<#
.SYNOPSIS
    Start the ClariX Stage 1 backend locally on Windows without modifying execution policy.
.DESCRIPTION
    Uses the project-local .venv Python directly. Checks whether the preferred port (default 8000)
    is free; if occupied, the ClariX entrypoint automatically selects an available fallback port
    and prints the actual URLs without terminating unrelated applications.
#>
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found at $VenvPython. Run 'python -m venv .venv' and install dependencies first."
}

Push-Location $RepoRoot
try {
    & $VenvPython -m api.app
}
finally {
    Pop-Location
}
