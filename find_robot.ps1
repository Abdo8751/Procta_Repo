# Find the Yanshee on the network the laptop is connected to right now.
# Usage (PowerShell, in this folder):   powershell -ExecutionPolicy Bypass -File find_robot.ps1
# It checks every address x.x.x.1 - x.x.x.254 of the laptop's network for the robot's ports:
#   9090 = YanAPI (robot control)   8000 = camera stream   22 = SSH (needed to copy YanAPI.py)

$cfg = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway } | Select-Object -First 1
if (-not $cfg) { Write-Host "Not connected to any network with a gateway."; exit 1 }
$myIp = $cfg.IPv4Address.IPAddress
$base = ($myIp -split '\.')[0..2] -join '.'
Write-Host "Laptop: $myIp on '$($cfg.NetProfile.Name)', gateway $($cfg.IPv4DefaultGateway.NextHop)"
Write-Host "Scanning $base.1 - $base.254 (about 5 seconds)..."

$tries = foreach ($i in 1..254) {
    $ip = "$base.$i"
    if ($ip -eq $myIp) { continue }
    foreach ($port in 9090, 8000, 22) {
        $c = New-Object Net.Sockets.TcpClient
        [pscustomobject]@{ ip = $ip; port = $port; c = $c; t = $c.ConnectAsync($ip, $port) }
    }
}
Start-Sleep -Seconds 4
$found = @{}
foreach ($x in $tries) {
    if ($x.t.IsCompleted -and -not $x.t.IsFaulted -and $x.c.Connected) {
        if (-not $found[$x.ip]) { $found[$x.ip] = @() }
        $found[$x.ip] += $x.port
    }
    $x.c.Dispose()
}

if ($found.Count -eq 0) {
    Write-Host "`nNo device answers on 9090 / 8000 / 22. Is the robot switched on and plugged into this router?"
} else {
    Write-Host "`nDevices with robot ports open:"
    foreach ($ip in ($found.Keys | Sort-Object { [int]($_ -split '\.')[3] })) {
        $ports = ($found[$ip] | Sort-Object) -join ', '
        $tag = if ($found[$ip] -contains 9090) { "   <-- probably the YANSHEE (YanAPI port 9090 open)" } else { "" }
        Write-Host ("  {0,-15} ports {1}{2}" -f $ip, $ports, $tag)
    }
}
Write-Host "`nAll devices the laptop can see on this network:"
arp -a | Select-String ([regex]::Escape($base) + '\.\d+\s') | ForEach-Object { "  " + $_.Line.Trim() }
