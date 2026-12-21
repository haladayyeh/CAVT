# Re-measures two eyes + second chance after two fixes: (1) the second chance only accepts an answer written by the
# LLM (no quote), (2) the LLM saying the sources conflict sets the conflict flag. Dummy set first (it is loaded).
# About 45-60 minutes; leave the laptop on the charger. Run from D:\CAVT:
#   powershell -ExecutionPolicy Bypass -File scripts\test_fixes.ps1
# Output on screen and in eval\fixes_log.txt (Claude reads that file).
Set-Location (Join-Path $PSScriptRoot "..")
$log = "eval\fixes_log.txt"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
Set-Content -Path $log -Value "two eyes $(Get-Date -Format s)" -Encoding UTF8

function Say($text) { Write-Host $text -ForegroundColor Cyan; Add-Content -Path $log -Value $text -Encoding UTF8 }
function Step($title, $command) {
    Say "== $title  ($(Get-Date -Format HH:mm))"
    cmd /c "$command 2>&1" | ForEach-Object { $_; Add-Content -Path $log -Value $_ -Encoding UTF8 }
}
function Docs() { return (cmd /c 'docker compose exec -T db psql -U cavt -d cavt -tAc "select count(*) from documents;"').Trim() }

Step "build" "docker compose build ai"
Step "unit tests" "docker compose run --rm ai python -m pytest -q tests"
Step "start" "docker compose up -d"
Say "waiting 60 s for the AI service to load its models..."
Start-Sleep -Seconds 60
$k = (Get-Content .env | Select-String '^INTERNAL_KEY=').ToString().Split('=', 2)[1]

foreach ($ds in @(
        @{ name = "dummy"; count = "133"; data = "data/cavt_dummy"; questions = "eval/questions_cavt.jsonl"; access = "" },
        @{ name = "hard"; count = "145"; data = "data/cavt_hard"; questions = "eval/questions_cavt_hard.jsonl"; access = "--dataset CAVT_Hard_Set --data data/cavt_hard" })) {
    Say "################ dataset: $($ds.name) ################"
    $docs = Docs
    Say "documents loaded now: $docs ($($ds.name) = $($ds.count))"
    if ($docs -ne $ds.count) {
        Step "fresh database" "docker compose down -v && docker compose up -d"
        Start-Sleep -Seconds 60
        Step "load documents" "docker compose exec -T ai python -m ingest.ingest $($ds.data)/documents.jsonl"
    }
    Step "access control" "python tests/security/check_access.py $($ds.access) --internal-key $k"
    Say "waiting 65 s: the API allows 10 logins a minute, the access check just used them"
    Start-Sleep -Seconds 65
    Step "eval (full answers)" "python eval/run_eval.py $($ds.questions)"
    Copy-Item eval\results.csv "eval\results_fixes_$($ds.name).csv" -Force
}
Step "second chances and LLM time" 'docker compose logs ai | findstr /C:"second chance" /C:"llm "'
Say "== done. Tell Claude: خلص"
