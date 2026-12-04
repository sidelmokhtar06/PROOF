# PROOF — Trust what you see

Verification layer for the Nuit de l'Info 2026 app (BGH "Data Detective" challenge).

## Pour le jury

**Essayer PROOF :** https://proof-letscode.netlify.app/ · **Le musée (défi principal) :** https://nuitprincipalsupnum.netlify.app/

PROOF enquête sur un chiffre que le Musée du Futur 2046 affiche vraiment : *Salle 1 — Médecine et santé humaine · 17 fiches*. On voit d'où il vient, fiche par fiche. On voit aussi ce qu'il devient quand une donnée est manquante, incohérente ou en double.

### Le parcours, en 2 minutes
1. **Ouvrir l'enquête** (Entrée) : le tiroir d'archives de la salle s'ouvre.
2. **D'où vient ce chiffre ?** La règle de calcul, et les fiches qui le composent.
3. **Examinez les fiches** : les fiches sont posées sur une table. La lampe, la chronologie et la comparaison révèlent les indices : un doublon, une fiche vide, une date impossible…
4. **Reconstruction et revue** : vous confirmez ou écartez chaque indice. Le chiffre se recalcule devant vous. C'est toujours un humain qui décide.
5. **Verdict** : « vérifié par contrôles », « à vérifier » ou « non concluant », jamais « vrai » ou « faux ».

Le musée affiche 17 fiches. Pour montrer l'enquête, PROOF ajoute 3 erreurs dans un rejeu, ce qui fait 20, et la page le signale. Sur les 104 vraies fiches du musée, PROOF ne trouve rien : il n'invente pas de problèmes.

### Vera, l'archiviste IA, vous guide
Vera accompagne la visite. Elle commente avec sa voix et ses sous-titres. Il y a deux façons de l'utiliser :

- **Parler avec elle.** Cliquez sur **« Parler à Vera »** en bas à droite, ou appuyez sur **/**. Posez une question en français, ou choisissez une suggestion :
  - *« D'où vient ce chiffre ? »* : elle répond aussitôt à partir des données du musée, sans recherche en ligne.
  - *« La fiche M-07 est-elle exacte ? »* : elle **cherche en ligne** (Wikipédia, web), lit les pages et cite ses sources. Vous voyez chacune de ses recherches en direct.
- **Cliquer sur une fiche de la table.** Vera vérifie ce que dit cette fiche. Les mots qu'elle cherche montent de la carte, puis une note apparaît avec son sceau (corroboré, à nuancer, contredit, non étayé, non vérifiable), sa réponse et ses sources. Une fiche déjà vérifiée s'affiche tout de suite. Sinon, sa recherche démarre seule et prend environ 20 à 30 s : continuez l'enquête pendant ce temps.

**L'IA ne décide pas.** C'est le code qui contrôle ce que Vera affirme. Une citation compte seulement si elle figure vraiment sur une page qu'elle a lue. Les dates sont comparées par le code. Une réponse de Vera ne change jamais le chiffre ni les indices. Si le code contredit l'IA, la page le dit.

### Raccourcis
**Entrée** ouvrir l'enquête · **/** parler à Vera · **Échap** fermer · **M** voir le musée (nouvel onglet) · **3** vérifier les six salles du musée.

---

## Start here
0. [`docs/HANDOFF.md`](docs/HANDOFF.md): **full context, current state and next steps (read first)**
1. [`docs/TEAM_PLAN.md`](docs/TEAM_PLAN.md): roles, folder ownership, Git rules, night schedule
2. [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md): the JSON contract between frontend and backend
3. [`TASKS.md`](TASKS.md): who is doing what right now
4. [`docs/NIGHT_DECISIONS.md`](docs/NIGHT_DECISIONS.md): fill this in at the start of the event

## Structure
```
backend/      Django + DRF (owner: A)
frontend/     PROOF page: plain HTML, CSS and JS, no build step (owner: B)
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
- `frontend/prototype/`: the PROOF Nocturne experience. Open `index.html` in a browser, or serve the folder:
  `python3 -m http.server -d frontend/prototype 5173`, then open http://localhost:5173
- To deploy it, put the `frontend/prototype/` folder on any static host (no build command).
- Why no framework: the page is a guided, animated experience with no build step, so it deploys anywhere, works offline and embeds in the national app as an iframe. The code is split by concern:
  ```
frontend/prototype/
  index.html    page markup only
  css/proof.css all the styles
  js/           the script, one file per part, loaded in order by index.html:
    boot.js       URL flags (?layout, ?embed), runs in <head>
    config.js     constants (SEAL, PERIOD, AUDIO_BASE) and icons
    data.js       the museum fiches (kept in sync with the backend by a test)
    engine.js     the 5 checks (same rules as backend/proof/subject.py)
    musee.js      the six-salle panel
    vera.js       Vera's lines (read by tools/make_voice.py)
    helpers.js    $, esc, sleep, shared flags
    audio.js      sound effects, ambient music, voice and subtitles
    state.js      investigation state S: init, compute, events
    scenes.js     scene switching, HUD, log
    chapters.js   chapters II-VI
    controls.js   toolbar
    frame.js      ?return / ?embed bridge to the national app
    drawer3d.js   the three.js drawer
    gate.js       chapter I and keyboard shortcuts
    main.js       start
  vendor/ voix/ audio/
  ```
  The JS files are plain scripts that share one scope, so order matters: a file may only use, at load time, what earlier files define.
- Vera's voice: `frontend/prototype/voix/*.mp3`. To regenerate them, put `ELEVENLABS_API_KEY` in `.env` and run
  `python3 tools/make_voice.py frontend/prototype/js/vera.js frontend/prototype/voix`
