# AGENTS.md

Instructions for any AI assistant working in this repo.

1. **Read [`docs/HANDOFF.md`](docs/HANDOFF.md) first.** It has the project, the demo data, the chosen design, the user's preferences and the prioritised next steps.
2. The chosen experience is `frontend/prototype/index.html` ("PROOF Nocturne"). Build on it. Don't redesign from scratch or reuse the rejected looks in `frontend/prototype/archive/`.
3. `backend/detective/` stays generic. Only `backend/proof/subject.py` is subject-specific.
4. `contracts/mock/` defines the API shapes. Change the mock and the tests together.
5. Never commit `.env` or any API key. Never put a key in browser code.
6. No AI attribution in commits, PRs or files. Commit or push only when the user asks.
7. Keep `docs/HANDOFF.md` up to date when something important changes.
