# Light reranker check (about 25 minutes). Run from D:\CAVT:
#   powershell -ExecutionPolicy Bypass -File scripts\try_light.ps1
# Screen + eval\try_light_log.txt (Claude reads it). Uses the documents already loaded (dummy set).
Set-Location (Join-Path $PSScriptRoot "..")
$log = "eval\try_light_log.txt"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
Set-Content -Path $log -Value "try_light $(Get-Date -Format s)" -Encoding UTF8
function Say($text) { Write-Host $text -ForegroundColor Cyan; Add-Content -Path $log -Value $text -Encoding UTF8 }
function Step($title, $command) {
    Say "== $title  ($(Get-Date -Format HH:mm))"
    cmd /c "$command 2>&1" | ForEach-Object { $_; Add-Content -Path $log -Value $_ -Encoding UTF8 }
}

Step "build" "docker compose build ai"
Step "restart ai" "docker compose up -d ai"
Say "waiting 60 s for the models..."
Start-Sleep -Seconds 60
Step "documents loaded" 'docker compose exec -T db psql -U cavt -d cavt -c "select count(*) from documents;"'
Step "search orders" 'docker compose run --rm -v "D:\CAVT\eval:/app/eval" -v "D:\CAVT\ai-service\tools:/app/tools:ro" ai python -m tools.retrieval_probe eval/questions_cavt.jsonl'
Step "eval" "python eval/run_eval.py eval/questions_cavt.jsonl"
Step "load 3 users" "python loadtest/run.py --users sara,hala,rana --duration 120"
Step "load 8 users" "python loadtest/run.py --users sara,ahmad,laith,hala,omar,dima,rana,noor --duration 120"
Step "memory" 'docker stats --no-stream --format "{{.Name}} {{.MemUsage}}"'
Step "rerank log" 'docker compose logs ai | findstr /C:"rerank" /C:"llm "'
Say "== DONE $(Get-Date -Format HH:mm). Tell Claude: خلص"
Write-Host "== DONE. Tell Claude: خلص" -ForegroundColor Green
