# Start Webots on the PROCTA exam hall with the repo's Python venv (numpy, OpenCV, ultralytics).
#   powershell -ExecutionPolicy Bypass -File sim\run_webots.ps1            # GUI
#   powershell -ExecutionPolicy Bypass -File sim\run_webots.ps1 -Batch     # fast, minimised; prints controller logs
# What runs is set in sim\run_config.json (mode, out folder); see sim\simcfg.py.
param([switch]$Batch, [string]$World = "exam_hall.wbt", [int]$TimeoutS = 900)
$sim = $PSScriptRoot
$repo = Split-Path $sim -Parent
$env:PATH = "$(Join-Path $repo '.venv\Scripts');$env:PATH"   # Webots starts Python controllers with the first python on PATH
$webots = if ($env:WEBOTS_HOME) { Join-Path $env:WEBOTS_HOME "msys64\mingw64\bin\webots.exe" } else { "C:\Program Files\Webots\msys64\mingw64\bin\webots.exe" }
$world = Join-Path $sim "worlds\$World"
if (-not $Batch) { & $webots $world; return }

$out = "results/sim_phase1"
$cfgFile = Join-Path $sim "run_config.json"
if (Test-Path $cfgFile) { $c = Get-Content $cfgFile -Raw | ConvertFrom-Json; if ($c.out) { $out = $c.out } }
$logs = Join-Path $repo "$out\logs"
$start = Get-Date
Write-Host "Webots batch run of $World -> $out (logs in $logs)"
$p = Start-Process -FilePath $webots -ArgumentList @("--batch", "--mode=fast", "--minimize", "`"$world`"") -PassThru
$seen = @{}
while (-not $p.HasExited) {
    Start-Sleep -Seconds 5
    $elapsed = [int]((Get-Date) - $start).TotalSeconds
    $files = Get-ChildItem "$logs\*.log" -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start }
    foreach ($f in $files) {
        $lines = @(Get-Content $f.FullName -ErrorAction SilentlyContinue)
        $n = if ($seen.ContainsKey($f.Name)) { $seen[$f.Name] } else { 0 }
        for ($i = $n; $i -lt $lines.Count; $i++) { Write-Host "[$($f.BaseName)] $($lines[$i])" }
        $seen[$f.Name] = $lines.Count
    }
    if (-not $files -and $elapsed -ge 60) {
        $title = (Get-Process webots-bin -ErrorAction SilentlyContinue | Select-Object -First 1).MainWindowTitle
        Write-Host "No controller has started after $elapsed s (Webots window: '$title'). If it shows empty.wbt the world failed to load: start without -Batch to see the error."
        break
    }
    if ($elapsed -ge $TimeoutS) { Write-Host "Timeout after $TimeoutS s"; break }
}
if (-not $p.HasExited) { Get-Process webots* -ErrorAction SilentlyContinue | Stop-Process -Force }
Write-Host "done after $([int]((Get-Date) - $start).TotalSeconds) s"
