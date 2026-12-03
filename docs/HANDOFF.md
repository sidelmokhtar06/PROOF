# PROOF: handoff

Everything a new person or AI assistant needs to continue the project without the earlier chat history. Read this first, then [`TEAM_PLAN.md`](TEAM_PLAN.md) and [`API_CONTRACT.md`](API_CONTRACT.md).

Last updated: 3 Dec 2026, before the event.

## 1. The project in one paragraph

**Nuit de l'Info 2026**, partner challenge by BGH: **"Data Detective : peut-on faire confiance à ce résultat ?"**. The event runs from Thursday 3 Dec 16:39 to Friday 4 Dec 08:01.

The brief:
- take a result that the national app **really shows**;
- explain where it comes from;
- show what changes when data is **missing**, **inconsistent** or **duplicated**.

The national subject is **"Musée des réussites de l'Humanité"**: achievements from 2006 to 2046. A teammate builds the national app. We build **PROOF**, an add-on that investigates one of its numbers.

The tagline is "Chaque chiffre a une histoire". The overall result says "needs attention", "inconclusive" or "verified by checks", never "true" or "false". A human always makes the final decision.

## 2. Where things are

| Path | What |
|---|---|
| `backend/detective/engine.py` | Generic engine (plain Python). Rules: `RequiredField` (optional `when` condition), `UniqueKey`, `Consistency`. Recalculates the value from the records instead of adding up deltas, and supports `exclude` and `include` effects. Any rule can be flag-only (`adjusts_count=False`, impact 0). |
| `backend/proof/subject.py` | **The adapter**, the only subject-specific file: the museum result "Nombre de fiches · Salle 1 — Médecine et santé humaine" (`salle_sante_fiches`) and its 5 rules (the museum's own editorial rules), worded in French. Records are the real fiches with a scenario applied, or live from the national app if `PROOF_SOURCE_URL` is set (it must return `[{id, fields}]`). |
| `backend/proof/data/musee_fiches.json` | **The national app's 104 real fiches** (6 salles), extracted from the organisers' PDF "Musée du Futur 2046 — Contenus par catégorie" (3 Dec 2026), itself taken from the app's `src/data/exhibitions/`. |
| `backend/proof/data/salle_sante.json` | 5 replayable scenarios on the 17 Salle 1 fiches (`propre`, `doublon`, `donnee_manquante`, `incoherence`, `complet`) and the 3 planted fiches M-18…M-20. The page embeds the same data (`BASE`, `PLANTED`, `DEMO_PATCH`) and the same 5 rules: keep them in sync. |
| `backend/proof/views.py`, `models.py` | Investigation, review, history and results endpoints. Tested against `contracts/mock/`. |
| `contracts/mock/*.json` | API shapes, the source of truth. Real museum responses (v1); see `docs/API_CONTRACT.md`. |
| `frontend/prototype/index.html` | **The chosen experience: "PROOF Nocturne"**, a single self-contained HTML file. It has its own JS copy of the engine and the museum data. Open it in a browser and it works offline, except for the Google fonts. |
| `frontend/prototype/voix/*.mp3` | Vera's 27 voice lines (ElevenLabs). |
| `frontend/prototype/archive/` | Two earlier versions **the user rejected** (see §5). For reference only; don't build on their look. |
| `tools/make_voice.py` | Regenerates the voice files from the page's `VERA` object. |
| `.env` (git-ignored) | `ELEVENLABS_API_KEY=sk_...`. Never commit it, never put it in the browser. |

The hosted previews (claude.ai, private to the owner) are copies of the files above. **The repo is the source of truth.**
- Nocturne: https://claude.ai/code/artifact/0c81f7d3-75ad-4b10-b7df-f439c5b48cbc
- Board v2 (rejected): https://claude.ai/code/artifact/7a56c193-a195-4187-9ec5-a63cdc8aca44
- Guided light table (rejected): https://claude.ai/code/artifact/6c40714a-8729-4ab3-9964-8d5bd85b60e4

## 3. The demo case: the museum data

**Since 3 Dec evening the backend and the page use the national app's real content** (`musee_fiches.json`). Page dataset `demo` = scenario `complet` (the app shows 20), `clean` = the 17 real fiches. Both give the same findings, IDs and wording.

**Result checked:** "Salle 1 — Médecine et santé humaine · Nombre de fiches : **17**". The app shows this on the salle's passport seal.
- **Rule:** count the fiches of the salle.
- **Record fields:** `salle, periode, titre, date, niveau, format, sources[]`. `periode` is the salle section (2006–2016, 2016–2026, 2026–2036, 2036–2046); `date` is as displayed and can hold several dates ("2005 · 2 décembre 2020"); `niveau` is one of the museum's 5 certainty levels.
- **Data:** the 17 real fiches M-01…M-17. Run on all 104 real fiches, the rules find **nothing** (tested). That is the proof PROOF doesn't invent problems.

### The museum's rules (from its "Mode de lecture")

| Rule | Type | Effect if confirmed |
|---|---|---|
| `CHK-FICHE-COMPLETE`: a fiche has a title, a date and a certainty level | missing_value | exclude → −1 |
| `CHK-FICHE-UNIQUE`: normalised title + years unique. Normalising = lower-case, remove accents, punctuation and small words | duplicate | exclude the copy → −1 |
| `CHK-PERIODE`: at least one date in 2006–2046, none after 2046 (M-06 "2005 · 2020" is valid) | inconsistent | exclude → −1 |
| `CHK-NIVEAU-PERIODE`: 2006–2026 uses Fait vérifié / Technologie existante / Recherche; 2026–2046 uses Projection / Scénario | inconsistent | **flag only, 0** |
| `CHK-SOURCE-FAIT`: a "Fait historique vérifié" cites at least one source | missing_value | **flag only, 0** |

The flag-only rules catch a fiche that promises more than it proves: the count is right but the trust badge isn't.

### Planted anomalies (scenario `complet`, the default)

Every planted fiche inflates the number, so **the app shows 20 and the truth is 17**.

| Records | Finding | Impact |
|---|---|---|
| M-18 "Thérapies géniques, première thérapie CRISPR autorisée" = copy of M-07 | duplicate | −1 |
| M-19 "Nouvelle fiche", no date, no level (empty draft) | missing_value | −1 |
| M-20 "Le premier hôpital martien", dated 2051 | inconsistent | −1 |
| M-14 (2036–2046 scenario) shown as "Technologie existante" | inconsistent | 0 |
| M-03 CRISPR, "Fait historique vérifié" with its sources removed | missing_value | 0 |

- **Look-alike that must NOT be flagged:** M-03 "CRISPR-Cas9, les ciseaux génétiques" (2012) shares the rare word "CRISPR" with the duplicate pair but has a different date. Shown as "cleared".
- **Real look-alikes across salles**, useful for the page: T-07/E-07 (both Nuit de l'Info 2018) and C-07/H-07 (both Nuit de l'Info 2020). The museum uses them on purpose in two salles each.
- **Numbers:** confirming everything gives 20 − 3 = **17**; the range is **17 to 20**. There is no "+1" case any more.
- Other scenarios: `doublon` 18 → 17, `donnee_manquante` 18 → 17 (+ M-03 badge), `incoherence` 18 → 17 (+ M-14 badge), `propre` 17 with no findings.

### Review model
- Statuses: `pending`, `confirmed`, `rejected`, `needs_info`. Each decision needs a written reason and a reviewer name.
- Overall result:
  - `needs_attention` while any finding is pending;
  - `inconclusive` if any needs info;
  - `verified_by_checks` otherwise.
- The original value is always kept.

### Event log (append-only)
Event types:
- `investigation_started`
- `clue_found`
- `comparison`
- `simulation`
- `finding_reviewed`
- `result_recalculated`
- `case_closed`

## 4. The experience: "PROOF Nocturne"

An interactive film in six chapters. Only one scene is on screen at a time.

| Chapter | What happens |
|---|---|
| **I. Ouverture** | The archive drawer in 3D (three.js), one drawer per museum salle: "Le passeport annonce 20 fiches. D'où vient ce chiffre ?" ARIA hands over to Vera (text only). "Ouvrir l'enquête" (↵) slides the Médecine drawer out and dips into the cards → chapter II; "Aller au verdict" (2) is the fast demo path. |
| **II. L'affaire** | Three beats timed to Vera's voice: the fiches appear; the rule (every published fiche counts once, and each must say when, how sure, and from where) leads to 20; then the visitor is invited to examine the records. The scene does not reveal the number of findings or mark suspect cards. |
| **III. La salle** | The fiches are dealt onto a table, headed "Examinez les fiches." Each card shows ID, certainty level, title, years and number of sources. Three tools in a bottom dock (keys 1–3):<br>• **Lampe UV**: missing fields glow as hidden ink: the empty draft M-19 (date, niveau) and the "verified fact" M-03 without sources;<br>• **Confronter**: tap one card and then another, or drag one onto another, for a full-screen comparison row by row (duplicate M-07/M-18; M-03 shares the rare word "CRISPR" and is explained as "similaire ≠ doublon");<br>• **Chronologie**: cards line up on a 2000–2056 timeline in Établi / Imaginé / Sans niveau lanes, with a "2026 · fin du documenté" line and a hatched "hors période" zone after 2046 (M-20 in 2051; M-14, a 2046 vision labelled "Technologie existante", sits in the Établi lane far after 2026).<br>Each clue found shows a full-width "02 / 05" banner and fills a slot in the header. "Un indice" gives a hint; "Révéler le reste" lets PROOF reveal the rest. |
| **IV. La reconstitution** | A big rolling counter applies each finding (20 → 19 → 18 → 17 → 17 → 17; the two flag-only findings show "0, le nombre tient, la fiche non"), then a ruler shows the range from 17 to 20. |
| **V. Le verdict** | One finding at a time: the evidence cards with the relevant fields highlighted, the impact, Confirmer / Rejeter / Besoin d'infos, suggested justifications, a required written justification and reviewer name, and **hold to stamp** (800 ms). A big stamp lands on the cards. |
| **VI. Épilogue** | Shows the original value and the value after the visitor's verdicts, the investigation status, and a summary of each decision with its justification and reviewer. A clue score and the full event log follow. Buttons: replay, revoir les verdicts, try the other dataset. |

### Visual identity (unslop pass, 3 Dec evening)

Audited with the **unslop** skill (heydamir, `~/.claude/plugins/cache/heydamir/unslop/*/skills/unslop/`). The previous look tripped most of its signs: violet + cyan neon, glows everywhere, a hologram, a glowing grid, floating particles, four typefaces, uppercase tracked labels and looping animations. Direction chosen with the user:
- **Product:** PROOF lets a Museum of the Future visitor see where a displayed number comes from and decide whether it holds.
- **Character:** patient, forensic, a little theatrical.
- **World:** the museum's archive after closing time: metal card drawers, paper index cards, one lamp.
- **Moment:** chapter I is a **three.js scene** (`vendor/three-0.149.0.min.js`, the last version with a classic build, so it works from `file://`): a 3×3 card-catalogue cabinet with one drawer per museum salle (plus three reserves). The Médecine drawer (Salle 1) is pulled out and holds the **real fiches** (ID, certainty level, title and years printed from the data). One warm spotlight, soft shadows. The camera eases in once; "Ouvrir l'enquête" slides the drawer out and the camera dips into the cards, then chapter II. If WebGL is unavailable, a flat card is shown instead (`.no3d`).
- **Signature:** the fiche number (M-07…) in IBM Plex Mono.

Rules now in the CSS:
- **Graphite ramp:** `--night #0d0f12`, `--ink #15181c`, `--ink-2 #1b1f24`, hairlines at 7–12% white. Text: `--paper #ecebe6`, `--paper-2 #a4a7ac`, `--muted #71757c`. No cyan.
- **One accent:** violet `--uv #9282f0`, flat, for selection, the current verdict tab and your stamps. Primary buttons are off-white with dark text. Orange `--fluo #ef7446` = a clue, mint `--ok #4cc38a` = verified; both stay semantic.
- **Type:** **Sora** for everything (the museum's face), weights 300–500, sentence case. Big numbers in Sora 300. **IBM Plex Mono** for IDs and meta. Only the museum header line ("MMXLVI · Year 2046 · Aile PROOF") and the "Retour au musée" link keep the museum's tracked caps.
- **No glows, washes or decorative loops.** Depth comes from surface steps. The UV lamp's fluorescent marks in chapter III are the one place that keeps a glow (it is the hands-on moment). One easing curve, `cubic-bezier(.22,1,.36,1)`.
- **Paper cards** (`#ebe6da`, ink `#1c1925`) are unchanged.

**Museum frame.** PROOF sits inside the national app: the header reads "Museum of the Future · MMXLVI · Year 2046 · Aile PROOF" in Sora, like the museum's. The opening has the museum's location plate (bottom left) and "Retour au musée" (M). Other chapters scroll, so they keep the way back in the "Outils" menu only. Linking from the national app: `index.html?return=<museum URL>` makes every "Retour au musée" go back there; without it, they return to the drawer. `?gate=0` skips chapter I (testing). `?layout=classic` restores the old header.

### Sound and voice
- **Sound effects** are made in the browser with Web Audio: tick, deal, whoosh, hit, thud, chime, buzz.
- **Ambient music** is optional and user-started, with its own volume control (8% default, adjustable to 30%). It lowers during Vera's spoken narration. `frontend/prototype/audio/cathedral-ambient.ogg` is "Cathedral in the forest (ambient loop)" by congusbongus, CC0 1.0: https://opengameart.org/content/cathedral-in-the-forest-ambient-loop
- **Vera** is the museum's archivist and narrator. Her lines are in the `VERA` object, and each key matches `voix/<key>.mp3` (`AUDIO_BASE = 'voix/'`).
  - Voice: ElevenLabs premade "Alice" (`Xb7hH8MSUJpSbSDYk0k2`), model `eleven_multilingual_v2`, French. "Matilda" (`XrExE9yKIg1WjnnlVkGX`) was also tested.
  - If an mp3 is missing, the page falls back to the browser's `speechSynthesis`. Subtitles are typed in sync; click to skip.
  - When you change a line in `VERA`, regenerate it:
    ```
    python3 tools/make_voice.py frontend/prototype/index.html frontend/prototype/voix --force
    ```
    `--force` regenerates every line. Delete one mp3 to regenerate just that line.
  - Free plan: 10,000 characters a month; the whole script is about 2,000.

### Status
- The script passes a syntax check, and the engine output was checked on both datasets. Desktop and mobile screenshots and ambience interactions were reviewed.
- **Not yet play-tested end to end** across all six chapters on desktop or phone. Do that before anything else.

## 5. What the user wants (taste and rules)

- **Goal:** "original, good looking, unique identity and creative". It must be enjoyable and interactive, not a dashboard.
- **Chosen direction:** **cinematic investigation**, a full-screen story with big typography and strong motion. **Keep the hands-on tools** (lamp, compare by tap or drag, timeline).
- **Rejected, don't go back:**
  - a minimal "paper and ink" guided walkthrough (felt flat, "not woow");
  - a dark floor-plan dashboard with a palette switcher and a case header bar ("I don't like anything about this version");
  - the generic navy/cyan "AI dashboard" look.
- **Avoid these clichés:**
  - purple-to-blue gradients;
  - near-black with a single acid-green accent;
  - cream, serif and terracotta;
  - newspaper-style hairlines.
- **Credit to keep:** "unslop by Damir Sokolovsky (@heydamir), CC BY 4.0" (used in the earlier versions' design pass).
- **Git:**
  - **no AI attribution** in commits, PRs or repo files (no "Co-Authored-By: Claude", no "Generated with…");
  - commit or push only when asked.
- **Privacy:**
  - don't send the user's email or personal details to outside services;
  - secrets only in `.env`;
  - rotate the ElevenLabs keys after the event.

## 6. What's left, in priority order

Context seen on event night: the national app is a 3D **"Museum of the Future"** (year 2046, English UI, a guide called **ARIA**, galleries behind coloured doors, a "passport 1/6", dark interface with thin cyan lines). PROOF's look and Vera's role should be adapted to fit inside it. That is the next frontend decision (B / Copilot).

1. **Play-test** `frontend/prototype/index.html` end to end on desktop and phone, including tap and drag comparison, and fix what breaks.
2. ✅ **Museum backend: done, on the real fiches** (3 Dec, evening). 27 tests pass (`cd backend && .venv/bin/python manage.py test`). How it maps to the BGH brief:
   - *consulter les données sources ou la règle* → `GET /api/investigations/{id}/sources/` (every fiche, `counted`, counting rule in words) + `formula`;
   - *rejouer un cas d'incohérence et comparer* → `POST /api/investigations/` with a `scenario`; compare `original_value` with `proposed_value` / `current_value`;
   - *accepter ou laisser à vérifier, choix et motif consultables* → `POST /api/findings/{id}/review/` (reason required), `GET /api/investigations/{id}/history/`, `GET /api/investigations/`.

   The mocks were regenerated from the real API. A local `db.sqlite3` that still holds old `salle_sante_exposees` investigations must be cleared: `.venv/bin/python manage.py reset_demo`.
   ✅ **The page now uses the real data too** (3 Dec, evening): built-in data, rules, texts, the 3D drawer labels and 14 of Vera's lines (re-recorded). Played through headlessly on desktop and phone with no console errors. Still ask the national-app teammate to confirm the app's "17" comes from the same `src/data/exhibitions/` data and what its field names are.
3. **Connect the page to the API.** Keep the single-file page (don't rewrite it in React overnight). Add a small layer that uses `GET/POST /api/...` when available and the built-in data otherwise. Send verdicts to the review endpoint and the log to history, so they survive a reload.
4. **`docs/INTEGRATION.md`** for the national-app teammate:
   - where the app shows the chosen salle's real result and a "Vérifier avec PROOF" button that links to us with the result key;
   - one endpoint from their side, `GET /api/proof/records?result=...` returning `[{id, fields}]`.

   For one real salle, get the exact result key, displayed label and value, calculation rule, complete source records, field meanings, and accepted values before replacing the demo. If possible, also get one known clean example and examples of data issues. Agree on the endpoint and mapping with the national-app teammate. The current page still has an embedded Salle Santé fixture and its own rules; the museum adapter and page API integration are not done. Keep subject specific mapping in `subject.py` and keep the page on the shared investigation contract.
5. **Deploy early.** API: Render, Railway or PythonAnywhere (`gunicorn config.wsgi`). Page: any static host (Netlify, Vercel, GitHub Pages).
6. **Jury material:**
   - a README section explaining where the 17 comes from (and the 20 of the demo case) and the three cases;
   - a 3-minute demo script (with "Aller directement au verdict" as a backup);
   - a screen recording in case the network fails.
7. Fill in `docs/NIGHT_DECISIONS.md` and the A/B names in `TEAM_PLAN.md`.

Idea agreed earlier, not started: a general `verify(result, source_records, validation_rules)` with rules declared in config, and a second small dataset (reservations) to prove PROOF works on any subject. The current backend reservations demo can serve as that second dataset.
