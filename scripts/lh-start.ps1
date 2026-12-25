# Launcher Hub adapter - start Log Viewer (LSC v1).
# Idempotent: already running = exit 0. Never blocks on input.
[CmdletBinding()]
param([switch]$DryRun)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lh-common.ps1')

try { $cfg = Get-LhConfig } catch { Write-LhLog $_.Exception.Message 'ERROR'; exit 8 }

$root = Get-LhProjectRoot
$port = 0
if ($cfg.port) { $port = [int]$cfg.port }
$url = [string]$cfg.url
$timeout = 120
if ($cfg.timeoutSeconds) { $timeout = [int]$cfg.timeoutSeconds }

if (Test-LhPort -Port $port) {
    if (Test-LhHttp -Url $url) {
        Write-LhLog ('already running on port ' + $port)
        exit 0
    }
    Write-LhLog ('port ' + $port + ' is in use but health check failed') 'ERROR'
    exit 3
}

if ($DryRun) {
    Write-Host ('[dry-run] root=' + $root)
    exit 0
}

$python = Find-LhPython -Root $root
if (-not $python) {
    Write-LhLog 'python was not found on PATH' 'ERROR'
    exit 8
}

Write-LhLog ('start: starting Log Viewer on port ' + $port)
try {
    # 端口来自 launcher.json（默认 8090）；与手动 --port 启动的实例互不干扰
    $pyCode = "import manage, sys; manage.APP_PORT = $port; manage.APP_URL = 'http://localhost:' + str($port); sys.exit(0 if manage.start_server(ensure_ui=True) else 1)"
    $null | & $python -c $pyCode
    $code = $LASTEXITCODE
} catch {
    Write-LhLog ('start failed: ' + $_.Exception.Message) 'ERROR'
    exit 1
}
if ($code -ne 0) {
    Write-LhLog ('manage.start_server exited with code ' + $code) 'ERROR'
    exit 1
}
if (Wait-LhHealthy -Port $port -Url $url -TimeoutSeconds $timeout) {
    Write-LhLog ('start: healthy on port ' + $port)
    exit 0
}
Write-LhLog ('start: not healthy after ' + $timeout + 's') 'ERROR'
exit 1
