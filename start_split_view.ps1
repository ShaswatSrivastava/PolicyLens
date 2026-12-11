$scriptsDir = Join-Path $PSScriptRoot "scripts"
$backendScript = Join-Path $scriptsDir "pane_backend.ps1"
$frontendScript = Join-Path $scriptsDir "pane_frontend.ps1"
$outputScript = Join-Path $scriptsDir "pane_output.ps1"

wt.exe -w new new-tab --title Backend powershell -NoExit -ExecutionPolicy Bypass -File "$backendScript" `; split-pane -V --title Frontend powershell -NoExit -ExecutionPolicy Bypass -File "$frontendScript" `; split-pane -H --title LiveOutput powershell -NoExit -ExecutionPolicy Bypass -File "$outputScript"
Write-Host "Opened 3-pane Windows Terminal split view for PolicyLens."
