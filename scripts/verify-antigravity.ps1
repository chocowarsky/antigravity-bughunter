[CmdletBinding()]
param(
    [switch] $ValidateInstalled,
    [switch] $H1Online,
    [switch] $LiveAgy
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $RepoRoot
try {
    $env:PYTHONPATH = "$RepoRoot;$RepoRoot\engine"

    Write-Host '=== Running engine unit tests ==='
    & python -m unittest discover -s engine
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host '=== Running tests/ regression suite ==='
    & python -m unittest discover -s tests
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host '=== Running research pipeline tests ==='
    & python research/reports/test_pipeline.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & python research/reports/test_citation_identity.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host '=== Running Antigravity native E2E verification ==='
    $e2eArgs = @('tests/antigravity/verify_e2e.py')
    if ($ValidateInstalled) { $e2eArgs += '--validate-installed' }
    if ($H1Online)          { $e2eArgs += '--h1-online' }
    if ($LiveAgy)           { $e2eArgs += '--live-agy' }
    & python @e2eArgs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}
