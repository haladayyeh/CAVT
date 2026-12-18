# Capacity test (T6): 3 concurrent users

```
docker compose up --build           # with the dataset ingested and the LLM you will demo with
python loadtest/run.py              # 3 users (sara, hala, rana), 120 s
python loadtest/run.py --users sara,hala,rana,ahmad,noor --duration 300   # stretch: 5 users
```

Each user logs in with their own account and asks questions from `eval/questions_cavt.jsonl` in a loop,
so the permission filter, search, the AI service and the LLM are all part of the measured time.
The script needs only the Python standard library.

Output: `loadtest/results.md` (table for the capacity sheet) and `loadtest/results.json` (every request).
Run `docker stats` in a second terminal during the test and write the peak CPU % and RAM of each container
next to the table, with the machine's CPU, RAM and the LLM model used.

The admin's **Audit & metrics** tab also shows live p50 / p95 / max response times of the last 200 answers.
