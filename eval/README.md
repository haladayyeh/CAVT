# Evaluation

| File | What |
|---|---|
| `questions_cavt.jsonl` | 31 questions on `CAVT_Dummy_Dataset`, asked by the dataset's 8 users |
| `questions_cavt_hard.jsonl` | 34 questions on `CAVT_Hard_Set` (held out) |
| `run_eval.py` | Signs in as each user through the API, asks each question, checks the cited documents and flags, prints pass/fail and the response time |
| `results_c_dummy.csv`, `results_c_hard.csv` | The latest full run (`scripts/test_c.ps1` / `test_c.sh`) |
| `measure_reading.py` | Reading and OCR quality against the answer key (`docs/reading_ocr_report.md`) |
| `benchmark.py` | Speed of the local model on this machine |
| `questions.jsonl` | The first, small question set on `data/sample` (what `run_eval.py` uses with no argument) |

Each question line: which user asks, the question, the documents that must be cited (`expect_docs`), the documents
that must **never** be cited (`forbid_docs`), and the expected flags (`no_evidence`, `conflict`).

```
python eval/run_eval.py eval/questions_cavt.jsonl
```

It exits with code 2 if any answer cites a document the user may not open. Results: `docs/test-results.md`.
