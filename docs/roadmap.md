# Roadmap: the next 6 months

Rules that stay the same at every step: permissions are checked in the database before the AI sees anything; the AI
never changes a document by itself; every answer cites its sources or says there is no evidence; no document text
goes to a cloud AI.

## AI (search and answers, reading documents)

| Month | What | Why |
|---|---|---|
| 1 | Run on a server with a GPU, reranker on | answers in seconds instead of 20 to 45 s; better ranking inside long manuals (it fixed Q07) |
| 1-2 | Better OCR for poor scans (image clean-up, a stronger Arabic OCR model) | the worst scans are still read at 20 to 60% |
| 2 | "Open the original scan" next to every answer from a scanned page | the user can check the paper in one click |
| 2-3 | Feedback buttons (right / wrong) on every answer, reviewed weekly | real questions become new test questions |
| 3 | Search inside one department or document type when the user picks it | fewer passages from unrelated manuals |
| 3-4 | Bigger local model on the server (e.g. 8B to 14B) for summaries and comparisons | better written answers, still with no cloud |
| 4-5 | More dialect words, abbreviations and document kinds (beyond audit and minutes), learnt from the feedback | more questions answered the way people really ask |
| 6 | A monthly quality report: pass rate, leaks (must stay 0), answer times | the organisation can see the quality over time |

## Infrastructure and integration

| Month | What | Why |
|---|---|---|
| 1 | Install on a CAVT server with HTTPS; the site reachable from the office network, not only from the machine itself | staff use it from their own PCs |
| 1 | Nightly `pg_dump` backup, kept 30 days, and one tested restore | the passages, approvals and audit log are not lost |
| 1-2 | Sign-in with CAVT's accounts (SSO, e.g. Active Directory / Entra ID); the demo user list and demo passwords removed | one account per person, roles from the directory |
| 2-3 | Read-only connector to the real DIWAN and shared folders; new and changed documents loaded every night | the answers follow the real archive, nothing is copied by hand |
| 3-4 | An approved filing suggestion moves the file in the shared folders (still only after a reviewer approves) | the filing work is finished, not only suggested |
| 4-5 | Monitoring: response times, errors and disk space, with an alert to IT | problems are seen before users report them |
| 6 | Audit log export for the quality office; a review of permissions with each department | the access rules stay right as people change roles |

⏳ Akram: check the infrastructure months against what the backend needs.
