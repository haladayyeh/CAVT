# Measures search by MEANING (app/search.py) against the current mix. Search order only, no full answers.
# About 25-40 minutes (the dummy set is reloaded). Run from D:\CAVT:
#   powershell -ExecutionPolicy Bypass -File scripts\test_meaning.ps1
# Output on screen and in eval\meaning_log.txt (Claude reads that file).
Set-Location (Join-Path $PSScriptRoot "..")
$log = "eval\meaning_log.txt"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
Set-Content -Path $log -Value "meaning $(Get-Date -Format s)" -Encoding UTF8

function Say($text) { Write-Host $text -ForegroundColor Cyan; Add-Content -Path $log -Value $text -Encoding UTF8 }
function Step($title, $command) {
    Say "== $title  ($(Get-Date -Format HH:mm))"
    cmd /c "$command 2>&1" | ForEach-Object { $_; Add-Content -Path $log -Value $_ -Encoding UTF8 }
}

Step "build" "docker compose build ai"
Step "unit tests" "docker compose run --rm ai python -m pytest -q tests"
Step "start" "docker compose up -d"
Say "waiting 60 s for the AI service to load its models..."
Start-Sleep -Seconds 60
$probe = 'docker compose run --rm -v "D:\CAVT\eval:/app/eval" -v "D:\CAVT\ai-service\tools:/app/tools:ro" ai python -m tools.meaning_probe'

$docs = (cmd /c 'docker compose exec -T db psql -U cavt -d cavt -tAc "select count(*) from documents;"').Trim()
Say "documents loaded now: $docs (hard set = 145)"
if ($docs -ne "145") {
    Step "fresh database" "docker compose down -v && docker compose up -d"
    Start-Sleep -Seconds 60
    Step "load hard set" "docker compose exec -T ai python -m ingest.ingest data/cavt_hard/documents.jsonl"
}
Say "################ hard ################"
Step "meaning probe (hard)" "$probe eval/questions_cavt_hard.jsonl"
Copy-Item eval\meaning_probe.csv eval\meaning_probe_hard.csv -Force

Say "################ dummy ################"
Step "fresh database" "docker compose down -v && docker compose up -d"
Say "waiting 60 s..."
Start-Sleep -Seconds 60
Step "load dummy set" "docker compose exec -T ai python -m ingest.ingest data/cavt_dummy/documents.jsonl"
Step "meaning probe (dummy)" "$probe eval/questions_cavt.jsonl"
Copy-Item eval\meaning_probe.csv eval\meaning_probe_dummy.csv -Force
Say "== done. Tell Claude: خلص"
