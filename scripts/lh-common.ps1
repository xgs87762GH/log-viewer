# Launcher Hub adapter helpers (LSC v1).
# No interactive calls: the hub runs these scripts without a console.
[CmdletBinding()]
param()

$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'

function Get-LhProjectRoot {
    return (Split-Path -Parent $PSScriptRoot)
}

function Get-LhConfig {
    param([string]$Root)
    if (-not $Root) { $Root = Get-LhProjectRoot }
    $path = Join-Path $Root 'launcher.json'
    if (-not (Test-Path -LiteralPath $path)) { throw ('launcher.json not found: ' + $path) }
    return (Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json)
}

function Write-LhLog {
    param([string]$Message, [string]$Level = 'INFO')
    $line = ('{0} [{1}] {2}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Level, $Message)
    try {
        $root = Get-LhProjectRoot
        $dir = Join-Path $root '.runtime'
        if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
        $path = Join-Path $dir 'launcher-hub.log'
        [System.IO.File]::AppendAllText($path, $line + [Environment]::NewLine, [System.Text.UTF8Encoding]::new($false))
    } catch { }
    if ($Level -eq 'ERROR') {
        [Console]::Error.WriteLine($line)
    } else {
        Write-Host $line
    }
}

function Test-LhPort {
    param([int]$Port, [string]$HostName = '127.0.0.1')
    if ($Port -le 0) { return $false }
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect($HostName, $Port, $null, $null)
        if (-not $iar.AsyncWaitHandle.WaitOne(800)) { return $false }
        $client.EndConnect($iar)
        return $true
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Get-LhPortPid {
    param([int]$Port)
    if ($Port -le 0) { return $null }
    try {
        foreach ($line in @(& (Join-Path $env:SystemRoot 'System32\netstat.exe') -ano)) {
            if ($line -match '^\s*TCP\s+\S+:(\d+)\s+\S+\s+LISTENING\s+(\d+)\s*$') {
                if ([int]$Matches[1] -eq $Port) { return [int]$Matches[2] }
            }
        }
    } catch { }
    try {
        $conn = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
        if ($conn.Count -eq 0) { return $null }
        return [int]$conn[0].OwningProcess
    } catch {
        return $null
    }
}

function Test-LhHttp {
    param([string]$Url, [int]$TimeoutSec = 3)
    if ([string]::IsNullOrWhiteSpace($Url)) { return $false }
    try {
        $req = [System.Net.WebRequest]::Create($Url)
        $req.Proxy = $null
        $req.Timeout = $TimeoutSec * 1000
        $resp = $req.GetResponse()
        $code = [int]$resp.StatusCode
        $resp.Close()
        return ($code -ge 200 -and $code -lt 400)
    } catch [System.Net.WebException] {
        $r = $_.Exception.Response
        if ($r) {
            $code = [int]$r.StatusCode
            if ($code -eq 401 -or $code -eq 403) { return $true }
        }
        return $false
    } catch {
        return $false
    }
}

function Test-LhHealthy {
    param([int]$Port, [string]$Url = '', [int]$TimeoutSec = 3)
    if ($Port -gt 0 -and -not (Test-LhPort -Port $Port)) { return $false }
    if ([string]::IsNullOrWhiteSpace($Url)) { return ($Port -gt 0) }
    return (Test-LhHttp -Url $Url -TimeoutSec $TimeoutSec)
}

function Wait-LhHealthy {
    param([int]$Port, [string]$Url = '', [int]$TimeoutSeconds = 60)
    $deadline = (Get-Date).AddSeconds([Math]::Max(1, $TimeoutSeconds))
    while ((Get-Date) -lt $deadline) {
        if (Test-LhHealthy -Port $Port -Url $Url) { return $true }
        Start-Sleep -Milliseconds 500
    }
    return (Test-LhHealthy -Port $Port -Url $Url)
}

function Find-LhPython {
    param([string]$Root)
    $venv = Join-Path $Root '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $venv) { return $venv }
    $cmd = Get-Command python -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd -and $cmd.Source) { return $cmd.Source }
    return $null
}
