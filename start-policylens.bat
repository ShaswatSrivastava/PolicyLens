@echo off
title PolicyLens Launcher

:: Default local dev DB & CORS when backend\.env does not override
if not exist "%~dp0backend\.env" (
    set "POLICYLENS_ENV=set DATABASE_URL=sqlite:///./data/policylens_dev.db && set CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:5175,http://127.0.0.1:5175"
) else (
    set "POLICYLENS_ENV=echo Using backend\.env configuration"
)

:: Start FastAPI Backend (port 8000)
start "PolicyLens Backend" cmd /k "cd /d "%~dp0backend" && %POLICYLENS_ENV% && .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000"

:: Start React Frontend (port 5175)
start "PolicyLens Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev -- --host 127.0.0.1 --port 5175"

:: Wait 4 seconds and open browser automatically
timeout /t 4 /nobreak >nul
start http://127.0.0.1:5175
