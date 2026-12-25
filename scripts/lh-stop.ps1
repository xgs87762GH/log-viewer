# Launcher Hub adapter - stop Log Viewer (LSC v1).
# Idempotent: already stopped = exit 0. Uses the project's own safe stop logic.
[CmdletBinding()]
param([switch]$DryRun)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lh-common.ps1')

try { $cfg = Get-LhConfig } catch { Write-LhLog $_.Exception.Message 'ERROR'; exit 8 }

$root = Get-LhProjectRoot
$port = 0
if ($cfg.port) { $port = [int]$cfg.port }

if (-not (Test-LhPort -Port $port)) {
    Write-LhLog ('stop: nothing listening on port ' + $port)
    exit 0
}

if ($DryRun) {
    Write-Host ('[dry-run] would stop port ' + $port)
    exit 0
}

$python = Find-LhPython -Root $root
if (-not $python) {
    Write-LhLog 'python was not found on PATH' 'ERROR'
    exit 8
}

Write-LhLog ('stop: stopping Log Viewer on port ' + $port)
try {
    # 只停止 launcher.json 指定端口（默认 8090）的实例，不影响其它 --port 实例
    $pyCode = "import manage; manage.APP_PORT = $port; manage.stop_own_services()"
    $null | & $python -c $pyCode
} catch {
    Write-LhLog ('stop failed: ' + $_.Exception.Message) 'ERROR'
    exit 1
}

$deadline = (Get-Date).AddSeconds(20)
while ((Get-Date) -lt $deadline) {
    if (-not (Test-LhPort -Port $port)) {
        Write-LhLog 'stop: port closed'
        exit 0
    }
    Start-Sleep -Milliseconds 300
}

Write-LhLog ('stop: port ' + $port + ' is still listening') 'ERROR'
exit 1
