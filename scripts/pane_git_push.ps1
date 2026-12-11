$Host.UI.RawUI.WindowTitle = "Git Steps 4-5: Remote & Push to GitHub"
Set-Location "$PSScriptRoot\.."

Write-Host "==========================================================" -ForegroundColor Green
Write-Host " PolicyLens GitHub Push — Steps 4 to 5 (Remote Push)" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green

Write-Host "`n[Step 4] Configured GitHub Remote" -ForegroundColor Yellow
git remote -v

Write-Host "`n[Step 5] Pushing 'main' to https://github.com/ShaswatSrivastava/PolicyLens.git ..." -ForegroundColor Yellow
$env:GIT_TERMINAL_PROMPT = "0"
$pushOut = git push -u origin main 2>&1
$pushExit = $LASTEXITCODE
$pushOut | ForEach-Object { Write-Host $_ }

if ($pushExit -eq 0) {
    Write-Host "`n[SUCCESS] PolicyLens pushed to https://github.com/ShaswatSrivastava/PolicyLens" -ForegroundColor Green
    exit 0
}

Write-Host "`n[ACTION NEEDED] GitHub repository 'ShaswatSrivastava/PolicyLens' was not found yet." -ForegroundColor Red
Write-Host "1. Open: https://github.com/new?name=PolicyLens  (create an EMPTY repo named 'PolicyLens', no README/gitignore)" -ForegroundColor Cyan
Write-Host "2. Press ENTER here once created — OR type an existing repo name under ShaswatSrivastava and press ENTER:" -ForegroundColor Cyan

Start-Process "https://github.com/new?name=PolicyLens"

while ($true) {
    $custom = Read-Host "`nPress ENTER to push to 'PolicyLens' (or enter existing repo name / full .git URL, or 'q' to exit)"
    if ($custom -eq "q") { break }
    if ($custom.Trim()) {
        $targetUrl = if ($custom.Trim() -match "^https?://") {
            $custom.Trim()
        } else {
            "https://github.com/ShaswatSrivastava/$($custom.Trim()).git"
        }
        git remote set-url origin $targetUrl
        Write-Host "Updated origin -> $targetUrl" -ForegroundColor Cyan
    }
    git push -u origin main
    if ($LASTEXITCODE -eq 0) {
        Write-Host "`n[SUCCESS] Pushed cleanly to GitHub!" -ForegroundColor Green
        git remote -v
        break
    }
    Write-Host "Push did not succeed yet. Verify the empty repository exists on GitHub and retry." -ForegroundColor Yellow
}
