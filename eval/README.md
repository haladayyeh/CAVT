# Evaluation set

`questions.jsonl` = the judged tests (T1–T6, slide 15) as runnable checks. Grow it to ~30+ questions.
Each line: which user asks, the question, documents that must appear (`expect_docs`),
documents that must NEVER appear (`forbid_docs`), and expected flags.

TODO (AI team): `run_eval.py` logs in as each user via the API, asks each question, and prints pass/fail + response time.
Run it before every merge to `main`. Its output becomes the "standard test results" deliverable.
