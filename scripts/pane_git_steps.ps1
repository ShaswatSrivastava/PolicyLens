$Host.UI.RawUI.WindowTitle = "Git Steps 1-3: Repo Init, Safety Audit & Commit"
Set-Location "$PSScriptRoot\.."

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " PolicyLens GitHub Push — Steps 1 to 3 (Local Repo)" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

Write-Host "`n[Step 1] Git Branch & Author Identity" -ForegroundColor Yellow
Write-Host ("Branch : " + (git branch --show-current))
Write-Host ("Author : " + (git config user.name) + " <" + (git config user.email) + ">")

Write-Host "`n[Step 2] Security & Artifact Exclusion Check (.gitignore)" -ForegroundColor Yellow
$trackedCount = (git ls-files | Measure-Object -Line).Lines
$sensitiveMatches = git ls-files | Select-String -Pattern "\.env$|\.db$|\.sqlite3$|node_modules|\.venv|chroma_db|\.test_artifacts"
Write-Host "Total tracked files : $trackedCount" -ForegroundColor Green
if ($sensitiveMatches) {
    Write-Host "WARNING: Sensitive or artifact files detected:" -ForegroundColor Red
    $sensitiveMatches | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
} else {
    Write-Host "Safety Check PASSED : 0 secrets (.env), 0 DBs, 0 node_modules/.venv tracked." -ForegroundColor Green
}

Write-Host "`n[Step 3] Local Commits & Status" -ForegroundColor Yellow
git status -sb
Write-Host ""
git log -n 2 --stat
