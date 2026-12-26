# Frontend and design system

The UI is a **Next.js** app (`frontend/`), exported as static files and served by nginx in the `ui` container (port 8081).
It talks only to the CAVT API; it never calls the AI service directly. Permissions are checked by the API on every request:
the UI only decides which pages to show.

| Part | Where |
|---|---|
| Welcome page and sign-in | `app/page.tsx`, `components/cavt/` |
| Workspace (after sign-in) | `app/workspace/page.tsx`, `components/workspace/` |
| API calls and types | `lib/cavt-api.ts` |
| Session (in `sessionStorage`, gone when the tab closes) | `lib/session.ts` |
| Saved chats | `lib/chats.ts` |
| Sample mode, development only (`pnpm dev` with no API running) | `lib/demo.ts` |
| Texts, Arabic and English | `components/cavt/i18n.ts`, `components/workspace/i18n.ts` |
| Colours, fonts, dark mode | `app/globals.css` |

Stack: Next.js 16, React 19, TypeScript, Tailwind CSS 4, shadcn / Base UI components, lucide icons.

## Who sees what

Each role signs in with its own kind of username (password for the demo accounts: `demo123`).

| Role | Username | Pages |
|---|---|---|
| Student | `st-…` (e.g. `st-omar`) | Ask |
| Employee | `emp-…` (e.g. `emp-sara`, `emp-rana`, `emp-noor`) | Ask, Add a file |
| Manager | `mgr-…` (e.g. `mgr-hala`, `mgr-ahmad`) | Overview, Ask, Add a file, Approvals, Documents, Agreements, Follow-ups |
| Admin | `adm-…` (e.g. `adm-dima`) | all of the above + Users, Audit log |

What each person can **open** is decided by the API (`AccessPolicy`), not by the page list:

- Admin: every document.
- Public: everyone, students included.
- Internal: all employees and managers.
- Confidential: staff of the owning department.
- Restricted: the manager of the owning department.
- Drafts: the owning department only.

## The pages

| Page | What it does |
|---|---|
| **Ask** | Chat. While the answer is prepared it shows the steps (permissions → search → reading → checking evidence) and a seconds counter. The answer appears word by word, then the numbered sources, the alerts and the response time. Suggested questions change with the role. The last five chats are kept. A source (the [n] in the answer or its card) opens the document at the cited passage: the quoted sentence and its page on top, and the passage highlighted in the text, scrolled into view. |
| **Add a file** | Upload Word, PDF or text (up to 10 MB). CAVT suggests the folder, department, owner, classification and tags. Nothing is filed: it goes to a reviewer. "My files" shows the review status. A scanned PDF uploaded here is not read with OCR yet: it is marked as needing OCR and the suggestion relies on its title. |
| **Approvals** | Files waiting for review, with the suggestion. Approve, reject, or change the folder, with a note. The original file never changes. |
| **Overview** | Counts (documents you can open, letters to follow up, files waiting for you), by department and status, latest documents, recent activity. |
| **Documents** | Every document you may open, and nothing else. Search by title, reference or sender; versions; the text. |
| **Agreements** | Letters and minutes with each partner, oldest first, with "Ask what was agreed". |
| **Follow-ups** | Incoming letters with no recorded reply, and letters we sent that still wait for an answer; due dates, "overdue", and "uncertain" when the data cannot tell. |
| **Users** (admin) | Add or edit users, their role and department; whether the AI service is running. |
| **Audit log** (admin) | Every sign-in, question and decision; median and 95% answer times; active users. |

## Answer alerts

Each alert is shown as text, never as a colour alone.

| Flag from the API | Shown as |
|---|---|
| `no_evidence` | No supporting document |
| `conflict` | Sources contradict each other: both are shown |
| `low_ocr_confidence` | Some text comes from a low-quality scan |
| `superseded_source` | Includes draft or old versions |
| `uncertain_status` | Status is uncertain |
| `unverified_numbers` | Check the numbers in the source |
| `citation_removed_by_access_policy` | Some sources were hidden by access policy |

A source that is not approved gets a status chip next to it (draft, superseded, unconfirmed).

## Look

Colours come from the CAVT × 42 kickoff deck.

| Token | Light | Use |
|---|---|---|
| `--primary` | `#AA131C` | CAVT crimson: main buttons, active tab, focus ring |
| `--primary-hover` / `--burgundy` | `#7A0E15` | hover, deep text on tints |
| `--background` | `#F7F4F0` | warm page background |
| `--card` | `#FDFCFA` | cards and panels |
| `--accent` / `--blush` | `#F9E7E8` | soft highlights |
| `--muted-foreground` | `#696366` | secondary text |

Status chips: approved green, draft and unconfirmed amber, superseded plain; review states: waiting amber, rejected red, approved green.
Classification levels: Public, Internal, Confidential, Restricted (عام، داخلي، سري، مقيّد).

- **Fonts:** Plus Jakarta Sans for Latin and IBM Plex Sans Arabic for Arabic, through `next/font`. They are downloaded at build time and served by our own nginx, so the browser makes no request outside the machine.
- **Languages:** Arabic (right to left) and English, switched at the top; every text is in both.
- **Dark mode:** a toggle; the choice is saved and applied before the first paint, so there is no white flash.
- **Sample mode (development only):** with `pnpm dev` and no API running, the pages show sample data and fixed example answers, with a clear "Sample data" banner. No AI model runs in this mode. The Docker build (port 8081) has no sample data: it talks only to the real API.

## Screens

All from the running system with the dummy dataset (26 Dec 2026).

| Screen | |
|---|---|
| Welcome page | ![](screenshots/01-welcome.png) |
| Sign-in: the username prefix says the role | ![](screenshots/02-sign-in.png) |
| Student: only Ask, and earlier chats | ![](screenshots/03-student-ask.png) |
| A forbidden question gets the uniform "no evidence" answer | ![](screenshots/04-student-no-evidence.png) |
| Manager overview, counted on what this person may open | ![](screenshots/05-manager-overview.png) |
| While the answer is prepared: the steps and a counter | ![](screenshots/06-answer-in-progress.png) |
| Two sources contradict each other: both shown, with the alert | ![](screenshots/07-conflict.png) |
| Approvals: nothing is filed until a reviewer decides | ![](screenshots/08-approvals.png) |
| Admin overview | ![](screenshots/09-admin-overview.png) |
| Audit log, in Arabic | ![](screenshots/10-audit-log-ar.png) |
| Users, in Arabic: role and department decide what each person opens | ![](screenshots/11-users-ar.png) |

## Build and run

```
docker compose up -d --build ui      # http://localhost:8081
# or, for development:
cd frontend && pnpm install && pnpm dev
```
