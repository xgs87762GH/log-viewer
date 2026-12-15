# Launcher Hub adapter - status Log Viewer (LSC v1).
# Contract: exit 0 = running, 2 = degraded, 5 = stopped, 7 = unknown, 8 = error.
# With -Json exactly one JSON object goes to stdout and nothing else.
[CmdletBinding()]
param([switch]$Json)

$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'lh-common.ps1')

$id = 'log-viewer'
$port = 0
$url = ''
$state = 'unknown'
$detail = ''
$pidValue = $null
$ports = @()

try {
    $cfg = Get-LhConfig
    if ($cfg.id) { $id = [string]$cfg.id }
    if ($cfg.port) { $port = [int]$cfg.port; $ports = @($port) }
    $url = [string]$cfg.url
    if ($port -gt 0 -and (Test-LhPort -Port $port)) {
        $pidValue = Get-LhPortPid -Port $port
        if ([string]::IsNullOrWhiteSpace($url) -or (Test-LhHttp -Url $url)) {
            $state = 'running'
            $detail = ('port ' + $port + ' listening, health ok')
        } else {
            $state = 'degraded'
            $detail = ('port ' + $port + ' listening, health check failed')
        }
    } elseif ($port -gt 0) {
        $state = 'stopped'
        $detail = ('port ' + $port + ' not listening')
    } elseif ($url) {
        if (Test-LhHttp -Url $url) { $state = 'running'; $detail = 'health ok' }
        else { $state = 'stopped'; $detail = 'health check failed' }
    } else {
        $detail = 'launcher.json needs port or url'
    }
} catch {
    $state = 'error'
    $detail = $_.Exception.Message
}

$code = 7
if ($state -eq 'running') { $code = 0 }
elseif ($state -eq 'degraded') { $code = 2 }
elseif ($state -eq 'stopped') { $code = 5 }
elseif ($state -eq 'error') { $code = 8 }

if ($Json) {
    [ordered]@{
        schema    = 'launcher-status/v1'
        id        = $id
        state     = $state
        detail    = $detail
        pid       = $pidValue
        ports     = $ports
        url       = $url
        checkedAt = (Get-Date).ToString('o')
    } | ConvertTo-Json -Compress
    exit $code
}

Write-Host ($id + ': ' + $state + '  ' + $detail)
if ($pidValue) { Write-Host ('  pid: ' + $pidValue) }
if ($url) { Write-Host ('  url: ' + $url) }
exit $code
