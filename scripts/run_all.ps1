# Everything the AI team needs measured, in one run (about 60-90 minutes; leave the laptop on the charger).
# Run from D:\CAVT:   powershell -ExecutionPolicy Bypass -File scripts\run_all.ps1
# Output on screen and in eval\run_all_log.txt (Claude reads that file). Results per dataset in eval\*_<dataset>.csv
Set-Location (Join-Path $PSScriptRoot "..")
$log = "eval\run_all_log.txt"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
Set-Content -Path $log -Value "run_all $(Get-Date -Format s)" -Encoding UTF8

function Say($text) { Write-Host $text -ForegroundColor Cyan; Add-Content -Path $log -Value $text -Encoding UTF8 }
function Step($title, $command) {
    Say "== $title  ($(Get-Date -Format HH:mm))"
    cmd /c "$command 2>&1" | ForEach-Object { $_; Add-Content -Path $log -Value $_ -Encoding UTF8 }
}

$ram = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
Say "machine: $ram GB RAM, $((Get-CimInstance Win32_Processor | Select-Object -First 1).Name)"
Step "ollama" "ollama --version"
Step "build (first time: downloads the reranker, ~2 GB)" "docker compose build ai"
Step "unit tests" "docker compose run --rm ai python -m pytest -q tests"

$k = (Get-Content .env | Select-String '^INTERNAL_KEY=').ToString().Split('=', 2)[1]
$probe = 'docker compose run --rm -v "D:\CAVT\eval:/app/eval" -v "D:\CAVT\ai-service\tools:/app/tools:ro" ai python -m tools.retrieval_probe'

foreach ($ds in @(
        @{ name = "dummy"; data = "data/cavt_dummy"; questions = "eval/questions_cavt.jsonl"; access = "" },
        @{ name = "hard"; data = "data/cavt_hard"; questions = "eval/questions_cavt_hard.jsonl"; access = "--dataset CAVT_Hard_Set --data data/cavt_hard" })) {
    Say "################ dataset: $($ds.name) ################"
    Step "fresh database" "docker compose down -v && docker compose up -d"
    Say "waiting 60 s for the AI service to load its models..."
    Start-Sleep -Seconds 60
    Step "load documents" "docker compose exec -T ai python -m ingest.ingest $($ds.data)/documents.jsonl"
    Step "access control" "python tests/security/check_access.py $($ds.access) --internal-key $k"
    Step "search orders (no LLM)" "$probe $($ds.questions)"
    Copy-Item eval\retrieval_probe.csv "eval\retrieval_probe_$($ds.name).csv" -Force
    Step "eval (full answers)" "python eval/run_eval.py $($ds.questions)"
    Copy-Item eval\results.csv "eval\results_$($ds.name).csv" -Force
    Step "memory" "docker stats --no-stream --format ""{{.Name}} {{.MemUsage}}"""
    Step "where the time goes" "docker compose logs ai | findstr /C:""llm "" /C:""rerank"""
}
Say "== ALL DONE $(Get-Date -Format HH:mm). Tell Claude: خلص"
Write-Host "== ALL DONE. Tell Claude: خلص" -ForegroundColor Green
