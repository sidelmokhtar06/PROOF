# Tasks

Put your letter on a task before starting it: `[ ] (A) ...`. Tick it when it meets the Definition of Done (`docs/TEAM_PLAN.md` §6).

## Today: prep (2 Dec), before the event

### Both
- [ ] Decide who is A and who is B, and write the names in `docs/TEAM_PLAN.md`
- [ ] Create the GitHub repo, push this skeleton, add your teammate as a collaborator
- [ ] Read `TEAM_PLAN.md` + `API_CONTRACT.md` together (15 min) and agree on or adjust them
- [ ] Set up a chat channel for the night; agree on hosting (e.g. API: Render/Railway/PythonAnywhere · UI: Vercel/Netlify)

### A — backend
- [x] `backend/`: Django + DRF + django-cors-headers, `requirements.txt`, `.env.example`
- [x] `detective/` engine on generic records: `RequiredField`, `UniqueKey`, `Consistency` rules + impact calculator
- [x] Sample dataset: clean records, 1 duplicate, 1 "similar but distinct" (missing value is covered in unit tests, so the demo data stays identical to the mock)
- [x] Unit tests: clean → no findings, duplicate → finding, similar-but-distinct → no finding (+ missing value, overlap, inconclusive)
- [x] `POST /api/investigations/` returns JSON **identical in shape** to `contracts/mock/investigation.json` (enforced by `proof/tests.py`)
- [x] Review, history and results endpoints + `reset_demo` command (ahead of schedule)
- [ ] Deploy a hello-world API once (prove that deployment works)

### B — frontend
- [x] ~~`frontend/`: Vite + React~~ Dropped: the page is plain HTML/CSS/JS in `frontend/prototype/` (see README). The React items below are superseded.
- [ ] `services/api.js`: mock mode reads `contracts/mock/*.json`
- [ ] Component shells: `ResultCard`, `VerificationStatus`, `FindingCard`, `EvidenceTable`, `ImpactComparison`, `ReviewForm`, `AuditTimeline`
- [ ] Design tokens (colours, fonts, spacing) from the blueprint §5
- [ ] Deploy a hello-world UI once

### Integration (end of prep)
- [ ] Flip `VITE_USE_MOCK=false` → one investigation works end to end locally

## Event night
See the schedule in `docs/TEAM_PLAN.md` §7. Add tasks here after Phase 2.

### Checkpoints
- [ ] 18:15 Decisions sheet done, contract v1 frozen
- [ ] 20:30 Main app shows the chosen result
- [ ] 22:30 Real end-to-end PROOF slice
- [ ] 23:00 Deploy #1 live
- [ ] 01:30 Review → recalculation → history works
- [ ] 03:30 🔒 Feature freeze
- [ ] 05:30 Deploy #2, all test cases pass
- [ ] 06:30 Demo rehearsed 3×
- [ ] 07:30 Submitted
