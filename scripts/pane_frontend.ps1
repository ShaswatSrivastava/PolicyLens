$Host.UI.RawUI.WindowTitle = "PolicyLens Frontend (Vite)"
Set-Location "$PSScriptRoot\..\frontend"
Write-Host "=== PolicyLens Frontend (React + TypeScript + Tailwind) ===" -ForegroundColor Green
Write-Host "App URL: http://127.0.0.1:5175" -ForegroundColor DarkGray
npm run dev -- --host 127.0.0.1 --port 5175
