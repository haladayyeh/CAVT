#!/usr/bin/env bash
# The full test on Linux, the same steps as scripts/test_c.ps1: both question sets, a fresh database for each,
# the access check over every user and document, then every question with full answers.
#   bash scripts/test_c.sh        output on screen and in eval/c_log.txt
cd "$(dirname "$0")/.."
. scripts/gpu.sh
LOG=eval/c_log.txt
echo "full test $(date -Iseconds)" > "$LOG"
say() { echo "$*" | tee -a "$LOG"; }
step() { say "== $1  ($(date +%H:%M))"; bash -c "$2" 2>&1 | tee -a "$LOG"; }
docs() { docker compose exec -T db psql -U cavt -d cavt -tAc "select count(*) from documents;" | tr -d '[:space:]'; }

say "Do not use the site while this runs: it shares the LLM and slows every answer."
rm -f docker-compose.override.yml
step "build" "docker compose build ai"
step "unit tests" "docker compose run --rm ai python -m pytest -q tests"
step "start" "docker compose up -d"
say "waiting 60 s for the AI service to load its models..."; sleep 60
KEY=$(grep '^INTERNAL_KEY=' .env | cut -d= -f2- | tr -d '\r')

run_set() {   # name, document count, data folder, questions, access-check options
    say "################ dataset: $1 ################"
    local now; now=$(docs)
    say "documents loaded now: $now ($1 = $2)"
    if [ "$now" != "$2" ]; then
        step "fresh database" "docker compose down -v && docker compose up -d"
        sleep 60
        step "load documents" "docker compose exec -T ai python -m ingest.ingest $3/documents.jsonl"
    fi
    step "documents and passages" "docker compose exec -T db psql -U cavt -d cavt -c 'select (select count(*) from documents) as documents, (select count(*) from chunks) as passages;'"
    step "access control" "python3 tests/security/check_access.py $5 --internal-key '$KEY'"
    say "waiting 65 s: the API allows 10 logins a minute, the access check just used them"; sleep 65
    step "eval (full answers)" "python3 eval/run_eval.py $4"
    cp eval/results.csv "eval/results_c_$1.csv"
}
run_set dummy 133 data/cavt_dummy eval/questions_cavt.jsonl ""
run_set hard 145 data/cavt_hard eval/questions_cavt_hard.jsonl "--dataset CAVT_Hard_Set --data data/cavt_hard"
step "title lists and second chances" "docker compose logs ai | grep -E 'second chance|llm '"
say "== done. Tell Claude: خلص"
