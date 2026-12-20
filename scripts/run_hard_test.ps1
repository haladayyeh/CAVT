# Held-out test on CAVT_Hard_Set: loads the hard set, checks access, runs the eval. Code is NOT changed here.
# Run from D:\CAVT:   powershell -ExecutionPolicy Bypass -File scripts\run_hard_test.ps1
# Everything is also written to eval\hard_test_log.txt so the AI team can read the result.
Set-Location (Join-Path $PSScriptRoot "..")
$log = "eval\hard_test_log.txt"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
Set-Content -Path $log -Value "hard test $(Get-Date -Format s)" -Encoding UTF8

function Step($title, $command) {
    $line = "== $title"
    Write-Host $line -ForegroundColor Cyan
    Add-Content -Path $log -Value $line -Encoding UTF8
    cmd /c "$command 2>&1" | ForEach-Object { $_; Add-Content -Path $log -Value $_ -Encoding UTF8 }
}

Step "1/5 fresh database" "docker compose down -v && docker compose up -d"
Write-Host "waiting 40 s for the AI service to load its model..."
Start-Sleep -Seconds 40
Step "2/5 load CAVT_Hard_Set" "docker compose exec -T ai python -m ingest.ingest data/cavt_hard/documents.jsonl"
Step "    count" 'docker compose exec -T db psql -U cavt -d cavt -c "select count(*) as documents from documents;"'
$k = (Get-Content .env | Select-String '^INTERNAL_KEY=').ToString().Split('=', 2)[1]
Step "3/5 access control" "python tests/security/check_access.py --dataset CAVT_Hard_Set --data data/cavt_hard --internal-key $k"
Step "4/5 eval on the held-out questions" "python eval/run_eval.py eval/questions_cavt_hard.jsonl"
Copy-Item eval\results.csv eval\results_hard.csv -Force
Add-Content -Path $log -Value "== 5/5 done" -Encoding UTF8
Write-Host "== 5/5 done. Tell Claude: خلص" -ForegroundColor Green
