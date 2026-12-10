# Read-only probe of the Yanshee REST API (port 9090). Only GET requests: nothing moves or changes.
# Saves every answer into robot_probe\ so it can be read later (even after switching networks).
# Usage:  powershell -ExecutionPolicy Bypass -File "C:\Users\Ar\Downloads\procta_yanshee\procta_yanshee\probe_robot.ps1" 192.168.1.12
param([string]$ip = "192.168.1.12")

$out = Join-Path $PSScriptRoot "robot_probe"
New-Item -ItemType Directory -Force $out | Out-Null
$paths = @(
    "/", "/v1/", "/v1/ui/", "/v1/swagger.json", "/v1/openapi.json", "/swagger.json", "/openapi.json",
    "/v1/devices/battery", "/v1/devices/versions", "/v1/servos/angles", "/v1/visions/streams"
)
$summary = @("probe of $ip at $(Get-Date -Format s)")
foreach ($p in $paths) {
    $url = "http://${ip}:9090$p"
    $name = ($p.Trim('/') -replace '[/\.]', '_'); if (-not $name) { $name = "root" }
    try {
        $r = Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 5
        [IO.File]::WriteAllText((Join-Path $out "$name.txt"), $r.Content)
        $line = "{0,-28} {1}  ({2} bytes)" -f $p, $r.StatusCode, $r.Content.Length
    } catch {
        $code = if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { "no answer" }
        $line = "{0,-28} {1}" -f $p, $code
    }
    Write-Host $line
    $summary += $line
}
$summary | Set-Content (Join-Path $out "summary.txt")
Write-Host "`nSaved to $out"
