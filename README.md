# PROOF — Trust what you see

Verification layer for the Nuit de l'Info 2026 app (BGH "Data Detective" challenge).

## Start here
0. [`docs/HANDOFF.md`](docs/HANDOFF.md): **full context, current state and next steps (read first)**
1. [`docs/TEAM_PLAN.md`](docs/TEAM_PLAN.md): roles, folder ownership, Git rules, night schedule
2. [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md): the JSON contract between frontend and backend
3. [`TASKS.md`](TASKS.md): who is doing what right now
4. [`docs/NIGHT_DECISIONS.md`](docs/NIGHT_DECISIONS.md): fill this in at the start of the event

## Structure
```
backend/      Django + DRF (owner: A)
frontend/     React + Vite (owner: B)
contracts/    Shared mock JSON, the source of truth for API shapes (owner: both)
docs/         Plan, contract, decisions
```

## Run locally

### Backend (API on http://localhost:8000/api)
```bash
cd backend
python -m venv .venv && .venv/bin/pip install -r requirements.txt   # or: uv venv && uv pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
.venv/bin/python manage.py test          # engine + API contract tests
.venv/bin/python manage.py reset_demo    # wipe investigations/history before a demo run
```
- `backend/detective/`: the generic engine (plain Python, no Django). Don't make it subject-specific.
- `backend/proof/subject.py`: **the adapter**, the only subject-specific file. Rewrite it on event night.
- Deploy env vars: see `backend/.env.example`. Start command: `gunicorn config.wsgi`.

### Frontend
- `frontend/prototype/index.html`: the PROOF Nocturne experience, a single file. Open it in a browser, or serve the folder:
  `python3 -m http.server -d frontend/prototype 5173`, then open http://localhost:5173
- Vera's voice: `frontend/prototype/voix/*.mp3`. To regenerate them, put `ELEVENLABS_API_KEY` in `.env` and run
  `python3 tools/make_voice.py frontend/prototype/index.html frontend/prototype/voix`
