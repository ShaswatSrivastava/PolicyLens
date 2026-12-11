$Host.UI.RawUI.WindowTitle = "PolicyLens Live Output & Tests"
Set-Location "$PSScriptRoot\..\backend"

Write-Host "=== Waiting for Backend (8000) & Frontend (5175)... ===" -ForegroundColor Yellow
$ready = $false
for ($i = 0; $i -lt 45; $i++) {
    try {
        $h = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 2
        $f = Invoke-WebRequest -Uri "http://127.0.0.1:5175" -TimeoutSec 2 -UseBasicParsing
        if ($h.status -eq "ok" -and $f.StatusCode -eq 200) {
            $ready = $true
            break
        }
    } catch {}
    Start-Sleep -Seconds 1
}

if ($ready) {
    Write-Host "`n[LIVE] Servers are UP!" -ForegroundColor Green
    Write-Host "Frontend: http://127.0.0.1:5175" -ForegroundColor Cyan
    Write-Host "Swagger : http://127.0.0.1:8000/docs" -ForegroundColor Cyan

    Write-Host "`n--- 1. /api/health ---" -ForegroundColor Magenta
    Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" | ConvertTo-Json -Depth 4

    Write-Host "`n--- 2. Deterministic Eligibility Check (Farmer, Income 1.8L) ---" -ForegroundColor Magenta
    $eligBody = @{
        language = "en"
        include_ai_explanation = $false
        save_to_profile = $false
        profile = @{
            age = 32
            annual_income = 180000
            occupation = "farmer"
            land_ownership = $true
            is_income_tax_payer = $false
            is_govt_employee = $false
            monthly_pension = 0
            has_bank_account = $true
            urban_or_rural = "rural"
            owns_pucca_house = $false
        }
    } | ConvertTo-Json -Depth 5
    $elig = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/eligibility/check" -ContentType "application/json" -Body $eligBody
    Write-Host ("Eligible: " + ($elig.eligible.scheme_id -join ", "))
    Write-Host ("Potentially Eligible: " + ($elig.potentially_eligible.scheme_id -join ", "))
    Write-Host ("Not Eligible: " + ($elig.not_eligible.scheme_id -join ", "))

    Write-Host "`n--- 3. LangGraph + ChromaDB Chat (Hinglish) ---" -ForegroundColor Magenta
    $chatBody = @{ message = "Meri annual income 2 lakh hai, main kaun si schemes ke liye eligible hoon?" } | ConvertTo-Json
    $chat = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/chat" -ContentType "application/json" -Body $chatBody
    Write-Host ("Language: " + $chat.language + " | Intent: " + $chat.intent + " | Mode: " + $chat.ai_mode + " | Citations: " + $chat.citations.Count)
    Write-Host $chat.reply

    Start-Process "http://127.0.0.1:5175"
} else {
    Write-Host "Servers did not become ready in time." -ForegroundColor Red
}

Write-Host "`n--- 4. Running Pytest Suite ---" -ForegroundColor Magenta
.\.venv\Scripts\pytest.exe -v
