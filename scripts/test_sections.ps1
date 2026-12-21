# Measures the "section line" change (every passage deep in a long section carries "§ <heading>").
# Both datasets are reloaded, because the passages change. About 40-60 minutes; leave the laptop on the charger.
# Run from D:\CAVT:   powershell -ExecutionPolicy Bypass -File scripts\test_sections.ps1
# Output on screen and in eval\sections_log.txt (Claude reads that file).
Set-Location (Join-Path $PSScriptRoot "..")
$log = "eval\sections_log.txt"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
Set-Content -Path $log -Value "sections $(Get-Date -Format s)" -Encoding UTF8

function Say($text) { Write-Host $text -ForegroundColor Cyan; Add-Content -Path $log -Value $text -Encoding UTF8 }
function Step($title, $command) {
    Say "== $title  ($(Get-Date -Format HH:mm))"
    cmd /c "$command 2>&1" | ForEach-Object { $_; Add-Content -Path $log -Value $_ -Encoding UTF8 }
}

Step "build" "docker compose build ai"
Step "unit tests" "docker compose run --rm ai python -m pytest -q tests"

$k = (Get-Content .env | Select-String '^INTERNAL_KEY=').ToString().Split('=', 2)[1]
$tools = 'docker compose run --rm -v "D:\CAVT\eval:/app/eval" -v "D:\CAVT\ai-service\tools:/app/tools:ro" ai python -m'
$count = 'docker compose exec -T db psql -U cavt -d cavt -c "select count(*) as passages, count(*) filter (where position(chr(10) || chr(167) in text) > 0) as with_section_line from chunks;"'

foreach ($ds in @(
        @{ name = "dummy"; data = "data/cavt_dummy"; questions = "eval/questions_cavt.jsonl"; access = "" },
        @{ name = "hard"; data = "data/cavt_hard"; questions = "eval/questions_cavt_hard.jsonl"; access = "--dataset CAVT_Hard_Set --data data/cavt_hard" })) {
    Say "################ dataset: $($ds.name) ################"
    Step "fresh database" "docker compose down -v && docker compose up -d"
    Say "waiting 60 s for the AI service to load its models..."
    Start-Sleep -Seconds 60
    Step "load documents" "docker compose exec -T ai python -m ingest.ingest $($ds.data)/documents.jsonl"
    Step "passages with a section line" $count
    Step "access control" "python tests/security/check_access.py $($ds.access) --internal-key $k"
    Step "search order (no LLM)" "$tools tools.retrieval_probe $($ds.questions)"
    Copy-Item eval\retrieval_probe.csv "eval\retrieval_probe_sections_$($ds.name).csv" -Force
    Step "eval (full answers)" "python eval/run_eval.py $($ds.questions)"
    Copy-Item eval\results.csv "eval\results_sections_$($ds.name).csv" -Force
}

# the hard set is still loaded: why the old misses miss (or now pass)
Step "trace of the old misses" "$tools tools.trace eval/questions_cavt_hard.jsonl CAVT-Q02 CAVT-Q03 CAVT-Q07 CAVT-Q09 CAVT-Q12 CAVT-Q15"
Say "== done. Tell Claude: خلص"
