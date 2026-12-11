$scriptsDir = Join-Path $PSScriptRoot "scripts"
$leftPane = Join-Path $scriptsDir "pane_git_steps.ps1"
$rightPane = Join-Path $scriptsDir "pane_git_push.ps1"

wt.exe -w new new-tab --title "Git Steps 1-3 (Init & Commit)" powershell -NoExit -ExecutionPolicy Bypass -File "$leftPane" `; split-pane -V --title "Git Steps 4-5 (GitHub Push)" powershell -NoExit -ExecutionPolicy Bypass -File "$rightPane"
Write-Host "Opened 2-pane Windows Terminal GitHub push split view for PolicyLens."
