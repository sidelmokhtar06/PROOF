# PROOF — Team Plan

Two people, one repo. **Read this together before writing any code.**

> Fill in names:
> - **A — Backend & data logic:** `__________`
> - **B — Frontend & UX:** `__________`

---

## 1. The one rule that prevents most conflicts

**Each person owns folders. The contract is shared.**

| Folder | Owner | Rule |
|---|---|---|
| `backend/` | A | Only A edits. B reports bugs, doesn't fix them. |
| `frontend/` | B | Only B edits. A reports bugs, doesn't fix them. |
| `contracts/` + `docs/API_CONTRACT.md` | **Both** | Change only after both agree in chat. Update the contract **first**, then code. |
| `docs/`, `TASKS.md`, `README.md` | Both | Small edits, pull before editing. |

Because you never touch the same files, Git merge conflicts become rare.

---

## 2. Roles

Remember: PROOF is a feature **inside the national-subject app**. You also have to build the main app. So each person owns their layer of **both** the main app and PROOF.

### A — Backend & data logic
- Django + DRF project, settings, CORS, deployment of the API
- **Main app:** models and endpoints for the national subject
- **PROOF engine** (`backend/detective/`): missing, duplicate and consistency checks, impact calculation
- Investigation, review and history endpoints (see `API_CONTRACT.md`)
- Sample dataset with known issues, plus unit tests for every rule
- Owns the question **"Is the number correct?"**

### B — Frontend & UX
- The PROOF page (plain HTML/CSS/JS, no build step; React was planned, then dropped), deployment of the UI
- **Main app:** the national-subject screens
- **PROOF UI:** ResultCard + "Can I trust this result?", investigation view, evidence explorer, before/after impact, review form, audit timeline
- `services/api.js` with a **mock switch**, so B is never blocked by A
- Responsive layout, accessibility, empty, error and loading states
- Owns the question **"Does the user understand it?"**

### Shared
- Choosing the result to verify and its business rule (night, Phase 1)
- The JSON contract
- End-to-end testing, the demo script and rehearsal, submission

---

## 3. Contract-first workflow

1. The contract lives in `docs/API_CONTRACT.md`. The example payloads live in `contracts/mock/*.json`.
2. **B** builds against the mock files (`VITE_USE_MOCK=true`).
3. **A** builds the API so that its real response **matches the mock shape exactly**.
4. To integrate, flip `VITE_USE_MOCK=false`. If something breaks, the difference from the mock is the bug.
5. Need a new field? Propose it in chat → both agree → update the contract and the mock → bump the version line in `API_CONTRACT.md` → then code.

**Never** rename a field silently. That's the #1 cause of 3 a.m. integration bugs.

---

## 4. Git workflow (keep it light)

- `main` must **always run**. Never push something broken to `main`.
- Work on short branches: `a/<topic>` or `b/<topic>` (e.g. `a/duplicate-rule`, `b/evidence-table`).
- Merge into `main` **at least every 1–2 hours**. Small merges, never one giant merge at 5 a.m.
- Before merging:
  1. `git pull origin main` into your branch
  2. run the app and check that nothing is broken
  3. merge (PR or fast merge), then tell your teammate "merged X, pull"
- Commit messages: `feat(backend): duplicate check`, `fix(frontend): status colour`, `docs: contract v2`.
- Never commit `.env`, `db.sqlite3`, `node_modules/` or `venv/` (already in `.gitignore`).

---

## 5. Communication rules

- **Blocked for more than 20 minutes → say it in chat.** Don't suffer in silence.
- **Checkpoint sync** (5 min, at each checkpoint in §7): each person says *done / next / blocked*. Tick boxes in `TASKS.md`.
- **Who decides:** backend and data rules → A. UX and wording → B. Scope → both. If you disagree for more than 5 minutes, **pick the simpler option** and move on.
- Before starting a task, put your letter on it in `TASKS.md` so you don't both do it.

---

## 6. Definition of done (for any task)

- [ ] Works locally from a fresh `git pull`
- [ ] Matches the contract (no extra or renamed fields)
- [ ] Error and empty states handled (frontend), or tested (backend rule)
- [ ] Merged into `main` and teammate told

---

## 7. Event night schedule (3 Dec 16:39 → 4 Dec 08:01)

| Time | Phase | A (backend) | B (frontend) | Checkpoint output |
|---|---|---|---|---|
| 16:39–17:30 | **1. Understand** | Together: read the national subject plus the full BGH instructions and submission requirements | same | `docs/NIGHT_DECISIONS.md` sections 1–2 filled |
| 17:30–18:15 | **2. Define** | Together: pick the result, fields, formula, 3 rules, demo scenario | same | `NIGHT_DECISIONS.md` done. **Contract v1 frozen** with real field names. Mock updated. |
| 18:15–20:30 | **3a. Main app core** | Subject models + API + seed data | Subject screens (on mock) | Main app shows the chosen result |
| 20:30–22:30 | **3b. PROOF vertical slice** | Adapter (subject data → records) + engine + `POST /investigations/` | Verify button → investigation view → finding → evidence → impact | **22:30: real end-to-end slice works** |
| 22:30–23:00 | **Deploy #1** | Deploy API | Deploy UI | Live URL works from a phone |
| 23:00–01:30 | **4. Review + trace** | Review endpoint, recalculation, history | Review form, timeline, status back on main card | Confirm → number changes → logged |
| 01:30–03:30 | **4b. Polish** | Edge cases: clean data, inconclusive, rejected finding | Responsive, a11y, empty and error states, visual polish | All 8 test cases from the blueprint pass |
| **03:30** | **🔒 FEATURE FREEZE** | Bug fixes only from here | same | |
| 03:30–05:30 | **5. Test + stabilise** | Manually check the calculation, reset/seed script | Test on another device or browser, no console errors | Deploy #2 |
| 05:30–06:30 | **6. Demo prep** | Rehearse the 90-second demo **3 times** on the deployed URL | Screenshots + backup video | Demo script final |
| 06:30–07:30 | **Submit** | Fill in the submission form using the real BGH requirements | same | **Submitted** |
| 07:30–08:01 | Buffer | Don't touch anything | | |

If you're late at a checkpoint, **cut scope, not the schedule**. The cut order (cut from the bottom first): animations → trust breakdown → replay → timeline styling → *never cut* evidence, impact or review.

Breaks: stagger short breaks, so one of you is always moving forward.

---

## 8. Keep the engine generic (so tonight's work survives the subject reveal)

The engine must not know what a "reservation" is. It works on:

```python
records = [{"id": "R-101", "fields": {...}}, ...]      # any subject
result_def = {
    "key": "available_places",
    "counts_record": lambda r: r["fields"]["status"] == "active",
    "compute": lambda counted: CAPACITY - len(counted),
}
rules = [RequiredField("ref"), UniqueKey("ref"), Consistency(...)]
```

On event night, A only writes an **adapter** (subject model → records) plus the subject-specific rules. Everything else is already built and tested.
