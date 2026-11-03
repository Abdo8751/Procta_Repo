# Start Webots on the PROCTA exam hall with the repo's Python venv (numpy, OpenCV, ultralytics).
#   powershell -ExecutionPolicy Bypass -File sim\run_webots.ps1            # GUI
#   powershell -ExecutionPolicy Bypass -File sim\run_webots.ps1 -Batch     # fast, no window, quits at the end
param([switch]$Batch, [string]$World = "exam_hall.wbt")
$sim = $PSScriptRoot
$venv = Join-Path (Split-Path $sim -Parent) ".venv\Scripts"
$env:PATH = "$venv;$env:PATH"                    # Webots starts Python controllers with the first python on PATH
$webots = if ($env:WEBOTS_HOME) { Join-Path $env:WEBOTS_HOME "msys64\mingw64\bin\webots.exe" } else { "C:\Program Files\Webots\msys64\mingw64\bin\webots.exe" }
$world = Join-Path $sim "worlds\$World"
if ($Batch) {
    & $webots --batch --mode=fast --minimize --stdout --stderr $world
} else {
    & $webots $world
}
