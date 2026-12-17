# Sample data (synthetic)

`documents.jsonl` is a tiny **synthetic** set so the whole stack runs on day 1.
Replace/extend it with the official hackathon sample data (target: 100+ records, Arabic + English, PDFs, scanned Arabic).

It already covers the judged scenarios:
- **Versions**: procurement procedure v1 (superseded) → v2 (approved) → v3 (draft, Arabic)
- **Partner agreement + contradiction**: Arabic letter says 40 trainees, minutes say 30
- **Follow-up**: one letter `pending` (overdue), one with unknown reply status (must be flagged)
- **Restricted**: HR salary memo mentions "procurement" but must never appear for non-HR users
- **Filing guide**: public, used for filing suggestions

Field reference: `docs/data-format.md`. PDFs go next to the jsonl and are referenced with `"file": "x.pdf"` instead of `"text"`.
