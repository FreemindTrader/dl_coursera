<#
.SYNOPSIS
    Starts the local Offline Coursera learning platform.

.DESCRIPTION
    Serves the built React frontend and the FastAPI backend on a single local port.
    The library is read from the configured library root; nothing leaves this machine.

    If the frontend has not been built yet, it is built with npm automatically.

.PARAMETER Port
    Local port to listen on. Default: 8000.

.PARAMETER NoBrowser
    Do not open the default browser once the server is ready.

.PARAMETER Rebuild
    Rebuild the frontend before starting.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\Start-OfflineCoursera.ps1

.EXAMPLE
    .\Start-OfflineCoursera.ps1 -Port 8010 -NoBrowser
#>
#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)]
    [int]$Port = 8000,

    [switch]$NoBrowser,

    [switch]$Rebuild
)

$ErrorActionPreference = 'Stop'

$platformRoot = $PSScriptRoot
$backend = Join-Path $platformRoot 'backend'
$frontend = Join-Path $platformRoot 'frontend'
$distIndex = Join-Path (Join-Path $frontend 'dist') 'index.html'
$baseUrl = "http://127.0.0.1:$Port"

if (-not (Test-Path (Join-Path (Join-Path $backend 'app') 'main.py'))) {
    throw "Backend not found under '$backend'. Keep this script inside offline_platform."
}

function Resolve-Python {
    $candidates = @()
    if ($env:OFFLINE_PLATFORM_PYTHON) { $candidates += $env:OFFLINE_PLATFORM_PYTHON }
    if ($env:USERPROFILE) {
        $candidates += (Join-Path $env:USERPROFILE '.conda\envs\00-Ian-AI\python.exe')
    }
    $command = Get-Command python -ErrorAction SilentlyContinue
    if ($command) { $candidates += $command.Source }

    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate)) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }
    throw 'Python 3.10+ was not found. Install it or set OFFLINE_PLATFORM_PYTHON to python.exe.'
}

$python = Resolve-Python

& $python -c "import fastapi, uvicorn" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw @"
The Python interpreter at '$python' cannot import FastAPI or uvicorn.
Install the backend requirements, then run this launcher again:

  & '$python' -m pip install -r '$(Join-Path $backend 'requirements.txt')'

"@
}

if ($Rebuild -or -not (Test-Path -LiteralPath $distIndex)) {
    $npm = Get-Command npm -ErrorAction SilentlyContinue
    if (-not $npm) {
        throw 'npm was not found. Install Node.js 20+ so the frontend can be built.'
    }

    Write-Host 'Building the frontend (first run only)...'
    Push-Location $frontend
    try {
        if (-not (Test-Path -LiteralPath (Join-Path $frontend 'node_modules'))) {
            & $npm.Source install
            if ($LASTEXITCODE -ne 0) { throw 'npm install failed.' }
        }
        & $npm.Source run build
        if ($LASTEXITCODE -ne 0) { throw 'npm run build failed.' }
    }
    finally {
        Pop-Location
    }
}

function Test-Platform {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri "$baseUrl/api/health" -TimeoutSec 2
        return $response.StatusCode -eq 200
    }
    catch {
        return $false
    }
}

if (Test-Platform) {
    Write-Host "The platform is already running at $baseUrl"
    if (-not $NoBrowser) { Start-Process $baseUrl }
    return
}

if (-not $NoBrowser) {
    # Poll health in the background so the browser opens on a live page.
    Start-Job -ScriptBlock {
        param($Url)
        for ($attempt = 0; $attempt -lt 60; $attempt++) {
            try {
                Invoke-WebRequest -UseBasicParsing -Uri "$Url/api/health" -TimeoutSec 2 | Out-Null
                Start-Process $Url
                return
            }
            catch {
                Start-Sleep -Seconds 1
            }
        }
    } -ArgumentList $baseUrl | Out-Null
}

Write-Host ''
Write-Host "Offline Coursera platform: $baseUrl"
Write-Host 'Keep this window open. Press Ctrl+C to stop the server.'
Write-Host ''

Push-Location $backend
try {
    & $python -m uvicorn app.main:app --host 127.0.0.1 --port $Port
}
finally {
    Pop-Location
    Get-Job -ErrorAction SilentlyContinue | Stop-Job -ErrorAction SilentlyContinue
    Get-Job -ErrorAction SilentlyContinue | Remove-Job -Force -ErrorAction SilentlyContinue
}
