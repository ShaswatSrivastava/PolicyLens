$Host.UI.RawUI.WindowTitle = "PolicyLens Backend (FastAPI)"
Set-Location "$PSScriptRoot\..\backend"
$env:DATABASE_URL = "sqlite:///./data/policylens_dev.db"
$env:CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5175,http://127.0.0.1:5175"
Write-Host "=== PolicyLens Backend (FastAPI + LangGraph + ChromaDB) ===" -ForegroundColor Cyan
Write-Host "Swagger UI: http://127.0.0.1:8000/docs" -ForegroundColor DarkGray
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
