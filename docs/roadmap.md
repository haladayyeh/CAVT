# Roadmap: the next 6 months

## AI (search and answers, reading documents)

| Month | What | Why |
|---|---|---|
| 1 | Run on a server with a GPU, reranker on | answers in seconds instead of 20 to 45 s; better ranking inside long manuals |
| 1-2 | Better OCR for poor scans (image clean-up, a stronger Arabic OCR model) | the worst scans are still read at 20 to 60% |
| 2 | "Open the original scan" next to every answer from a scanned page | the user can check the paper in one click |
| 2-3 | Feedback buttons (right / wrong) on every answer, reviewed weekly | real questions become new test questions |
| 3 | Search inside one department or document type when the user picks it | fewer passages from unrelated manuals |
| 3-4 | Bigger local model on the server (e.g. 8B to 14B) for summaries and comparisons | better written answers, still with no cloud |
| 4-5 | More dialect and abbreviation words, learnt from the feedback | more questions answered the way people really ask |
| 6 | A monthly quality report: pass rate, leaks (must stay 0), answer times | the organisation can see the quality over time |

Rules that stay the same at every step: permissions are checked in the database before the AI sees anything; the AI never changes a document by itself; every answer cites its sources or says there is no evidence.

## Infrastructure and integration (Akram)

> To be written by Akram: connection to the real DIWAN, organisation sign-in (SSO), deployment on a server, backups.
