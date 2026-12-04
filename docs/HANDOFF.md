# PROOF: handoff

Everything a new person or AI assistant needs to continue the project without the earlier chat history. Read this first, then [`DATA_AUDIT.md`](DATA_AUDIT.md) (the data, checked against the organisers' PDF), [`TEAM_PLAN.md`](TEAM_PLAN.md) and [`API_CONTRACT.md`](API_CONTRACT.md).

Last updated: 4 Dec 2026 (ambient music on by default, quiet).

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
| `backend/proof/subject.py` | **The adapter**, the only subject-specific file: one result per salle, "Nombre de fiches · Salle N — …" (`salle_sante_fiches` for Salle 1, then `salle_technologie_fiches`, `salle_environnement_fiches`, `salle_espace_fiches`, `salle_societe_fiches`, `salle_energie_fiches`), and the same 5 rules for each (the museum's own editorial rules), worded in French. Records are the real fiches; Salle 1 can also have a replay scenario applied (the other salles: real data only, `propre`). Or live from the national app if `PROOF_SOURCE_URL` is set (it must return `[{id, fields}]`). |
| `backend/proof/data/musee_fiches.json` | **The national app's 104 real fiches** (6 salles), extracted from the organisers' PDF "Musée du Futur 2046 — Contenus par catégorie" (3 Dec 2026), itself taken from the app's `src/data/exhibitions/`. Also `salles`: the 6 salles with their seal and the number of fiches it declares. Checked field by field against the PDF (`docs/DATA_AUDIT.md`). |
| `backend/proof/data/salle_sante.json` | 5 replayable scenarios on the 17 Salle 1 fiches (`propre`, `doublon`, `donnee_manquante`, `incoherence`, `complet`) and the 3 planted fiches M-18…M-20. The page embeds the same data (`BASE`, `PLANTED`, `DEMO_PATCH`) and the same 5 rules: keep them in sync. |
| `backend/proof/views.py`, `models.py` | Investigation, review, history and results endpoints. Tested against `contracts/mock/`. |
| `contracts/mock/*.json` | API shapes, the source of truth. Real museum responses (v1); see `docs/API_CONTRACT.md`. |
| `frontend/prototype/` | **The chosen experience: "PROOF Nocturne"**. Plain HTML/CSS/JS, no framework, no build: `index.html` (markup), `css/proof.css`, and `js/*.js` (one file per part, loaded in order; the file map is in the README). It has its own JS copy of the engine (`js/engine.js`) and the museum data (`js/data.js`, all 104 fiches; a backend test keeps them in sync). Open `index.html` in a browser and it works offline, except for the Google fonts. |
| `frontend/prototype/voix/*.mp3` | Vera's 26 scripted voice lines (ElevenLabs); `c3_clean.mp3` and `o_q.mp3` are not referenced by the page. |
| `frontend/prototype/archive/` | Two earlier versions **the user rejected** (see §5). For reference only; don't build on their look. |
| `tools/make_voice.py` | Regenerates the voice files from the page's `VERA` object. |
| `backend/proof/vera.py`, `vera_instructions.md` | **Vera, the AI archivist** (see §7). `POST /api/vera/ask/`. The instructions file is plain French text anyone can edit. |
| `.env` (git-ignored) | `ELEVENLABS_API_KEY`, `OPENROUTER_API_KEY`, `TAVILY_API_KEY` (read by Django settings). Never commit it, never put it in the browser. |

The hosted previews (claude.ai, private to the owner) are copies of the files above. **The repo is the source of truth.**
- Nocturne: https://claude.ai/code/artifact/0c81f7d3-75ad-4b10-b7df-f439c5b48cbc
- Board v2 (rejected): https://claude.ai/code/artifact/7a56c193-a195-4187-9ec5-a63cdc8aca44
- Guided light table (rejected): https://claude.ai/code/artifact/6c40714a-8729-4ab3-9964-8d5bd85b60e4

## 3. The demo case: the museum data

**Since 3 Dec evening the backend and the page use the national app's real content** (`musee_fiches.json`). Page dataset `demo` = scenario `complet` (replay: the salle counts 20), `clean` = the 17 real fiches. Both give the same findings, IDs and wording.

**Result checked:** "Salle 1 — Médecine et santé humaine · Nombre de fiches : **17**". Printed in the official content ("Sceau du Vivant · Nombre de fiches : 17"). Our JSON matches the PDF exactly on all 104 fiches, and all 6 seal counts are right (see `DATA_AUDIT.md`).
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

The real data has no anomalies, so the demo is a **replay**: the salle counts 20 while the museum's seal says 17. The page says so ("Le musée publie 17 fiches. Dans ce rejeu, la salle en compte 20."). Never present the 20 as a number the app really shows. Each planted error breaks one of the museum's written rules (table in `DATA_AUDIT.md` §4).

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
| **I. Ouverture** | The archive drawer in 3D (three.js), one drawer per museum salle: "Le musée publie 17 fiches. Dans ce rejeu, la salle en compte 20. Lequel croire ?" (real data: "…en compte 17. Le chiffre tient-il ?"; the 17 is `SEAL` in the page). ARIA hands over to Vera (text only). "Ouvrir l'enquête" (↵) slides the Médecine drawer out and dips into the cards → chapter II; "Aller au verdict" (2) is the fast demo path. "Vérifier les six salles du musée" (3), or a click on any salle's drawer, opens **"Le musée entier"**: the same 5 rules run on every salle's real fiches, count vs seal, 104 fiches · 6/6 seals exact · 0 anomaly. Clicking the Médecine drawer opens the investigation. Also in "Outils" and the épilogue. |
| **II. L'affaire** | Three beats timed to Vera's voice: the fiches appear; the rule (every published fiche counts once, and each must say when, how sure, and from where) leads to 20; then the visitor is invited to examine the records. The scene does not reveal the number of findings or mark suspect cards. |
| **III. La salle** | The fiches are dealt onto a table, headed "Examinez les fiches." Each card shows ID, certainty level, title, years and number of sources. Three tools in a bottom dock (keys 1–3):<br>• **Lampe UV**: missing fields glow as hidden ink: the empty draft M-19 (date, niveau) and the "verified fact" M-03 without sources;<br>• **Confronter**: tap one card and then another, or drag one onto another, for a full-screen comparison row by row (duplicate M-07/M-18; M-03 shares the rare word "CRISPR" and is explained as "similaire ≠ doublon");<br>• **Chronologie**: cards line up on a 2000–2056 timeline in Établi / Imaginé / Sans niveau lanes, with a "2026 · fin du documenté" line and a hatched "hors période" zone after 2046 (M-20 in 2051; M-14, a 2046 vision labelled "Technologie existante", sits in the Établi lane far after 2026).<br>Each clue shows a compact banner with its title, affected fiche IDs and count effect. "Pourquoi ?" expands the explanation, and the banner stays open while it is expanded. "Un indice" gives a hint; "Révéler le reste" lets PROOF reveal the rest. |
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

**Museum frame.** PROOF sits inside the national app: the header reads "Museum of the Future · MMXLVI · Year 2046 · Aile PROOF" in Sora, like the museum's. The opening has the museum's location plate (bottom left) and "Voir le musée ↗" (M). Other chapters scroll, so they keep the way back in the "Outils" menu only. Every "Voir le musée ↗" (and M) opens the national app, https://nuitprincipalsupnum.netlify.app/ (`MUSEUM_URL` in `js/frame.js`), **in a new tab** so the investigation stays open (4 Dec: we can't change the national app, so this is the only link between them). `index.html?return=<URL>` overrides it (http/https only). In `?embed=1` mode the button tells the parent iframe to close instead. `?gate=0` skips chapter I (testing). `?layout=classic` restores the old header.

**Embed mode (overlay inside the national app).** The museum opens `index.html?embed=1&origin=<museum origin>` in a full-screen iframe. Pause its own 3D first (`MuseumExperience` already has `frameloop={active ? 'always' : 'never'}`). In embed mode:
- the page takes the museum's palette (graphite `#070a10`, cyan `#9fdcff`, violet `#8a6cff`);
- "Retour au musée" becomes "Retour à l'aile I". It closes with Échap or M, and there is a "Retourner dans l'aile I" button on the epilogue.

`?quality=low` (the museum's own flag) skips the three.js drawer and uses the flat card.

The page sends `postMessage` to `origin` (or to the referrer's origin):
- `proof:ready` on load;
- `proof:result` when the case is closed;
- `proof:close` when the visitor leaves.

Each message has `{type, version:1, result_key, original_value, current_value, status, findings, reviewed, closed}`. The museum must check `event.origin`, hide the iframe on `proof:close`, and store `current_value`/`status` for the passport seal ("17 fiches · vérifié par PROOF" when `status` is `verified_by_checks` and `closed`). Tested with a stand-in host page: 20 → 17, `verified_by_checks`, and the iframe hides on Échap.

### Sound and voice
- **Sound effects** are made in the browser with Web Audio: tick, deal, whoosh, hit, thud, chime, buzz.
- **Ambient music is on by default, quiet (4 Dec, the user's choice).** Browsers allow sound only after a click or a key, so it starts on the visitor's first one (usually "Ouvrir l'enquête") and fades in over 3 s to 6% (adjustable to 30% in Outils → Ambiance). It drops to a quarter under Vera's voice. A **"Musique"** button (speaker icon + word) in both headers, the opening's and the main one, turns it off in one click; the choice and the volume are remembered (`localStorage` `proofMusic`, `proofMusicVol`). In embed mode it stays off (the museum may have its own sound) unless `?music=1`; `?music=0` forces it off. The track is preloaded (2.9 MB) so it starts without waiting. A first key press now also unlocks Vera's voice (before, only a click did). Code: `js/audio.js`. `frontend/prototype/audio/cathedral-ambient.ogg` is "Cathedral in the forest (ambient loop)" by congusbongus, CC0 1.0: https://opengameart.org/content/cathedral-in-the-forest-ambient-loop
- **Vera** is the museum's archivist and narrator. Her lines are in the `VERA` object, and each key matches `voix/<key>.mp3` (`AUDIO_BASE = 'voix/'`).
  - Voice: ElevenLabs premade "Alice" (`Xb7hH8MSUJpSbSDYk0k2`), model `eleven_multilingual_v2`, French. "Matilda" (`XrExE9yKIg1WjnnlVkGX`) was also tested.
  - If an mp3 is missing, the page falls back to the browser's `speechSynthesis`. Subtitles are typed in sync; click to skip.
  - When you change a line in `VERA`, regenerate it:
    ```
    python3 tools/make_voice.py frontend/prototype/js/vera.js frontend/prototype/voix --force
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

## 6. Current state and what's left, in priority order

### State at the last handoff (3 Dec 2026, night)
- **Data audited** against the organisers' PDF: our JSON matches it exactly on all 104 fiches, all 6 seal counts are right, the real data has **no anomalies**. The demo is therefore a **replay** of Salle 1 (20 counted vs the seal's 17), and the page says so. Full details: [`DATA_AUDIT.md`](DATA_AUDIT.md).
- **All six salles can be checked**: backend (one result per salle, `/api/results/` returns 6, replays only on Salle 1) and page ("Le musée entier" panel: 104 fiches · 6/6 seals exact · 0 anomaly; opened by any 3D drawer, key 3 at the gate, "Outils", the épilogue).
- **Backend**: 30 tests pass (`cd backend && .venv/bin/python manage.py test`). Contract v1.2, mocks regenerated from the real API.
- **Page**: tested headlessly (Playwright + system Chromium) on desktop and phone: both datasets, fast path, clean path to the épilogue, panel, keys, 3D drawer picking. No console errors. Not yet played through by a human.
- **Not committed yet** (as of this handoff): the audit, the six-salle work and this update. Commit them first if `git status` still shows them. `frontend/prototype/voix/c3.mp3` has a local change made by the user: leave it to them.

### Next steps
1. **Keep verdicts after a reload** (BGH: *choix et motif consultables*). Not started. In `frontend/prototype/js/`:
   - state lives in `S` (built by `init(ds)` in `state.js`); verdicts are written in `decide(f, status, reason)` (`chapters.js`) as `f.review = {status, reason, reviewer}`; the log is `S.events` via `addEvent()`; `restart()` rebuilds everything.
   - **Minimum:** save `{ds, reviews by finding id, events, reviewer}` to `localStorage` (wrapped in try/catch) after each `decide`/`addEvent`, restore it in `init` for the same `ds`, clear it on "Rejouer". Finding IDs are stable (`F-001`… in detection order).
   - **Better:** a small optional API layer: `POST /api/investigations/` (`result_key: salle_sante_fiches`, `scenario: complet` for `demo` / `propre` for `clean`), then `POST /api/findings/{id}/review/` on each verdict, `GET /api/investigations/{id}/history/` for the log. Fall back to the built-in data when the API is unreachable. API finding IDs look like `INV-001-F-001`; map them by `rule_id` + `record_ids`. Keep the page framework-free and build-free; put it in a new `js/api.js` loaded before `state.js`.
2. **Integration into the national app** (BGH: *intégrer un contrôle à l'application que vous réalisez pour le sujet national*). Needs the national-app teammate: a "Vérifier avec PROOF" button next to each salle's seal, linking to the page with `?return=<museum URL>` (already supported). Ask them: is the seal's count computed from the fiche list or written in the data? (If written, "declared vs counted" becomes a real check.) Real field names in `src/data/exhibitions/`? Optionally `GET /api/proof/records?result=...` returning `[{id, fields}]` for `PROOF_SOURCE_URL`. **Done (4 Dec): [`INTEGRATION.md`](INTEGRATION.md)** is the drop-in React `ProofOverlay` (iframe overlay + seal update) for the national-app teammate. The user chose the overlay over a plain link. PROOF is deployed at https://proof-letscode.netlify.app/.
3. ~~Read BGH's full brief~~ Done 4 Dec: copied into [`NIGHT_DECISIONS.md`](NIGHT_DECISIONS.md) §2. The page lists no deliverables or form fields.
4. **Deploy early.** API: Render, Railway or PythonAnywhere (`gunicorn config.wsgi`; clear old data with `manage.py reset_demo`). Page: any static host. Test from a phone.
5. **Human play-test** of all six chapters on desktop and phone (hold to stamp, drag to compare, typing reasons).
6. **Jury material:** README section (where the 17 comes from, why the 20 is a replay, the three cases, "104 fiches · 0 anomalie"); a 3-minute demo script with "Aller au verdict" as backup; a screen recording.
7. Optional: republish the hosted claude.ai preview; fill in `docs/NIGHT_DECISIONS.md` and the A/B names in `TEAM_PLAN.md`.
8. After the event: rotate the ElevenLabs key.

How the backend maps to the BGH brief:
- *consulter les données sources ou la règle* → `GET /api/investigations/{id}/sources/` (every fiche, `counted`, counting rule in words) + `formula`;
- *rejouer un cas d'incohérence et comparer* → `POST /api/investigations/` with a `scenario`; compare `original_value` with `proposed_value` / `current_value`;
- *accepter ou laisser à vérifier, choix et motif consultables* → `POST /api/findings/{id}/review/` (reason required), `GET /api/investigations/{id}/history/`, `GET /api/investigations/`.

Idea agreed earlier, not started: a general `verify(result, source_records, validation_rules)` with rules declared in config, and a second small dataset to prove PROOF works on any subject.

## 7. Vera, the AI archivist (3 Dec, night)

Agreed with the user: Vera **searches online by herself** to check what fiches say, and the **code** decides what holds. The rules (count) stay; this is a second question: "les fiches disent-elles vrai ?".

- **Original model choice:** `nvidia/nemotron-3.5-super-vl:free` on OpenRouter (free NVIDIA model), reasoning off, ~1.6 s per turn. That was the single provider before the provider resilience update below. At the time, an earlier Google AI Studio key received 403 for this project. The newer local Gemini key has not been tested.
- **Search tools** the model chooses from: `chercher_wikipedia` (free), `chercher_web` (Tavily, ~1,000 free credits/month), `lire_page` (public http(s) only, no local addresses). Max 3 search rounds.
- **The code overrules the AI:** a quote counts only for the words really on a page Vera read (`verified_quote`; the rest is trimmed), a date counts only if the verified words contain it; each fiche date is compared by code (same year = `corroborated`, ±1 = `to_qualify`, more = `contradicted`, no verified proof = `unsupported`); sources rated `reference` / `press` / `other`. Projections and scenarios return `not_checkable` without calling the AI. An AI answer never changes a count or a finding. Shape: `docs/API_CONTRACT.md` (VeraAnswer), example `contracts/mock/vera_ask.json` (a real run on M-07).
- **Tests:** `proof/test_vera.py`, fake model and pages, no quota spent. 44 tests pass.
- **Observed in real runs:** the model splits a multi-date fiche and checks each date; it sometimes finishes a truncated quote with a sentence it never saw (caught and trimmed), and sometimes cites a commercial site when an official one exists (shown as `other`).

### Speed (measured on M-07)
19.4 s → **11.9 s** total, first visible event at 0 s, first searches at ~1.6 s; same question again **0.05 s**. How: searches asked in one turn run in parallel, the 3 Wikipedia articles are fetched in parallel, searches and pages are cached in memory for 6 h, finished answers are cached for 6 h (Django cache), and the endpoint streams events (NDJSON) so the page shows each search live. Most of what remains is the 3 model turns (the last one, writing the answer, ~4 s).

### Hardening (3 Dec, late)
- **Rate limit per visit, not per IP:** the page sends a random `X-Proof-Visitor` id per visit (everyone at the event shares one wifi address; behind a host's proxy everyone can look the same). `VERA_RATE` default 30/hour per visit. The real cap is **`VERA_DAILY_CALLS`** (default 45 model calls/day for everyone, under the free ~50): past it, Vera stops and saved checks take over.
- **Cache survives restarts:** Django file cache in `backend/.cache/` (git-ignored, `CACHE_DIR` to move it; tests use memory). On a host with an ephemeral disk, point `CACHE_DIR` at the persistent disk.
- **Saved checks:** `python manage.py vera_precheck [M-07 …] [--limit N] [--force]` checks fiches ahead of time into `backend/proof/data/vera_checks.json` (committed). Resumable, saves after each fiche, stops cleanly on the quota. The suggested questions "La fiche M-07 / M-03 est-elle exacte ?" are saved, so they answer instantly. **Every checkable Salle 1 fiche is saved (4 Dec):** corroborated strong: M-02, M-09; corroborated weak: M-03 (only instagram.com for 2012), M-04, M-07, M-08, M-18 (re-run with `--force`, now via OpenRouter); unsupported (no quote the code could confirm, which is not "false"): M-01, M-05, M-06 (2005 weak, 2020 unsupported), M-10 (2023 weak). Projections (M-11…M-17, M-20) need no check. Re-running the unsupported ones with `--force` on another day may find better pages. The full Salle 1 run cost ~26 Gemini calls (≈3 per fiche).
- **Fixed (4 Dec): a spent daily budget now switches provider.** `_spend_call` past `VERA_DAILY_CALLS` raised a plain `VeraUnavailable`, so once Gemini's 45 were used Vera stopped for the day with OpenRouter's 45 untouched. It now raises `ProviderUnavailable(provider, "budget_spent", retryable)`: the router switches to OpenRouter and Gemini cools down for 1 h. Test: `test_a_spent_gemini_budget_switches_to_openrouter`.
- **Fixed (4 Dec): the budgets reset every 5 minutes.** `_bump` used `cache.incr()`, which on Django's file cache re-saves the counter with the default 300 s timeout, so `VERA_DAILY_CALLS` and `TAVILY_MONTHLY_CALLS` were forgotten 5 minutes after the last call and never really capped anything (seen: Gemini 45/45 → 0, the month's searches 22 → 0). `_bump` now reads and re-sets with the full lifetime, under a lock. Test: `FileCacheBudgetTests` (the in-memory test cache doesn't have the bug, so the older tests missed it). The counters for 4 Dec were restored by hand to the known minimum (Gemini 45, OpenRouter 16, Tavily 22); the real usage may be higher.
- **Clicking a card reads saved notes first:** `GET /api/vera/checks/` (saved checks + the 6 h answer cache, no AI, no rate limit). Only a fiche with no saved note starts a live search (since 4 Dec it starts by itself on the click; the user said the budget can take it), plus the chat.
- **Stricter checks:** a quote must be on topic (it, or the page within 400 characters of it, names the fiche's achievement: title/source words cut to 6 letters so French and English meet, plus acronyms); a corroborated date is `weak` unless backed by a reference/press source or two sites; a far-off source year is a contradiction only if the AI agrees.
- **Deploy:** run gunicorn with threads, the stream holds a worker for ~12 s: `gunicorn config.wsgi --workers 2 --threads 8 --timeout 90`.

### In the page (first version, built)
- `js/api.js`: `askVera(question, {ficheId, onEvent})` reads the stream; `API_BASE` is `http://localhost:8000/api` or `?api=<url>`; `apiWarm()` opens the connection when the panel opens. Errors come back as `{code}`: `offline`, `timeout`, `rate_limited`, `vera_unavailable`…
- **"Parler à Vera" (chat, 4 Dec, the user's choice; replaces "no chatbot window" below).** `js/archiviste.js` + `#veraFab` and `#ask` in `index.html` + styles at the end of `css/proof.css`. A launcher pill bottom-right on every chapter, the opening included (icon only on phones, lifted above the tool dock in chapter III; hidden while a drawer, the confrontation, a clue banner or an interstitial is open). It opens a chat panel anchored bottom-right (bottom sheet on phones); also `/` or Outils → "Parler à Vera"; Escape closes. Vera greets with the 3 suggested questions; the thread stays while the page is open; the reset icon starts a new conversation. Enter sends, Shift+Enter is a new line, the send button becomes "stop" while she searches.
  - **The launcher's robot (4 Dec, the user's choice).** A small inline-SVG automaton (graphite head, violet eyes and antenna bulb, a flickering violet jet) flies in from the upper left in a swaying curve, hovers over Vera's avatar and dives into it (2.6 s); the avatar answers with a violet ring and a burst of its voice bars. Plays once ~1.2 s after the page opens and once ~2.6 s after first reaching the table (chapter III). Skipped under reduced motion, while the chat is open or while the launcher is hidden. Code: `fabBot()` at the end of `js/archiviste.js`, the `.fab-bot` styles after `.vera-fab` in `css/proof.css`, the trigger in `go()` (`js/scenes.js`).
  - Each question is still one `POST /api/vera/ask/` (no history sent; API unchanged). A fiche named in a question (`M-07`, any case) becomes the **context chip** "À propos de M-07 …" above the input, and follow-ups without a fiche number are sent with that `fiche_id`; × removes it. Only a real follow-up keeps it (`isFollowUp`: 4 words or fewer, starts with et/mais/pourquoi…, or points back with elle/sa/ses/cette fiche…; "a-t-elle" inversion ignored). A question with its own subject clears the chip: found in the 4 Dec rehearsal, "Qui a découvert les cellules iPS ?" after M-07 was judged against M-07's dates and stamped "Non étayé".
  - **Rehearsed against the real API (4 Dec, OpenRouter):** local answer and saved check instant, a new question 9.5 s, stop works, server down shows "archives fermées", no page errors. The stop button cancels the page's wait, but the server finishes the search (and spends its calls).
  - Each answer: live search log in Vera's bubble → seal + answer + one seal per date + source slips (folded under "N sources citées" when more than 2) + "N recherches · X s". If the code overrules the AI, it says so. API down: "Les archives externes sont fermées cette nuit". In chapter III the cited fiche pings on the table.
  - **Questions about PROOF's own data are answered in the page, without the AI** (`js/veralocal.js`, `veraLocal(question, ficheId, named)`; loaded before `archiviste.js`). The count ("D'où vient ce chiffre ?", the first suggestion; "pourquoi 20 ?"), the five rules, a fiche ("c'est quoi M-19 ?", "pourquoi M-18 est signalée ?", or just "Et M-03 ?"), the six salles, the current verdict, and "bonjour". It answers from the engine's own findings (`S.findings`, their `explanation`/`why`, `compute()`, `range()`, `MUSEE`): instant, no quota, can't fail. Shown with the label "Données du musée · sans recherche en ligne", no seal, plus the engine's rows and, for a checkable fiche, a chip "La fiche M-xx est-elle exacte ?" to go online.
  - **No spoilers:** before chapter IV it only mentions clues the visitor has found ("Aucune règle ne l'a encore signalée dans votre enquête…"); from the reconstruction on it tells everything, with the range and the current value.
  - Routing: words like exacte / vrai / vérifier / en ligne / qui a / inventé always go online (`VL_ONLINE`), so the saved fiche checks still answer. A fiche carried only by the context chip doesn't take over a general question ("pourquoi 20 ?").
- **Vera's notes on the table (4 Dec).** `js/veranotes.js` + `.vn` styles at the end of `css/proof.css`. In chapter III, **click a fiche** (or Enter on it; replaced hovering on 4 Dec, the user's choice). The card's tool action (lampe, chronologie, confronter) still runs too. Then the words Vera typed into her searches and the domains she read rise from the card in a faint violet mist, then condense into a paper slip with her seal, her answer, the sources and the check date. Clicking another fiche dissolves it and the next one forms; clicking the table, scrolling or Escape closes it. The first view of a fiche replays the search; later views are compact. Once seen, a small seal glyph stays next to the fiche ID.
  - **Saved notes first.** The page reads `GET /api/vera/checks/` once (saved checks + the same check asked live by anyone in the last 6 h; never calls the AI). Projections show "Non vérifiable" from their `niveau`, without the API. A fiche Vera hasn't checked **starts a live search on the click, no button**: one live search at a time (a second unchecked fiche waits, then starts when the first ends); after an error or "Arrêter", "Relancer la recherche" (V) or another click on the fiche searches again; with the real searches rising as they happen. The slip counts the searches and seconds and says "Continuez l'enquête" (a live check takes 20–30 s); a dashed ring turns next to the fiche ID while she works, even after the pointer leaves; when done the card pings, gets its seal, and Vera's subtitle says the verdict. A saved check shows its seal ~0.8 s after the slip opens (the rising words are decoration, they keep drifting behind it). "Voir ses preuves" (V) opens the chat on the same question (answered instantly from cache). API down: "Les archives externes sont fermées cette nuit".
  - **Vera never contradicts the table (4 Dec).** Every Vera request (hover and chat) sends the page's dataset (`scenario`: `complet` for the replay, `propre` for the real fiches) and the backend checks the fiche as the table shows it (`vera.fiche_by_id(fid, scenario)`). The code answers by itself, before any saved or cached AI answer: no date = "Rien à vérifier" (M-19); dates in the future = "Non vérifiable", whatever level the fiche claims, so M-14 in the replay reads "se présente comme « Technologie existante », mais ses dates (2036–2046) sont dans l'avenir" (backs the clue, never reveals its real level). A check depends on title, date and level only, so M-03's saved check still applies in the replay, and its slip adds "La fiche ne cite aucune source : celles-ci viennent de mes recherches. Elle doit les citer." Every slip ends with "Je vérifie ce que dit la fiche, pas si elle doit être comptée." Switching dataset clears Vera's notes on the table.
  - Hidden while dragging, while one card is selected in Confronter, and while a clue banner, the confrontation, a drawer or an interstitial is open. Closes on a click outside the fiches, scroll, resize or Escape. Works on touch screens too (tap). Reduced motion: no mist or rising words, the slip fades in.
- **Run locally:** `cd backend && .venv/bin/python manage.py runserver` and `python3 -m http.server 5173 --directory frontend/prototype`, then open `http://localhost:5173/?gate=0` and press `/`. In DEBUG every origin is allowed (CORS); in production set `CORS_ALLOWED_ORIGINS`.
- Tested in Chromium (desktop and phone): stream, cache, Escape, API down, no page errors.

### Provider resilience (3 Dec, late)
- Vera now tries Gemini `gemini-3.8-flash` first when `GEMINI_API_KEY` is configured, then switches once to the existing OpenRouter model on access errors, rate limits, timeouts, network errors or provider failures. The visitor sees the switch in the live search log. Evidence validation and the `VeraAnswer` shape are unchanged.
- If neither provider can answer, a saved fiche check is used when available; otherwise Vera reports that the archives are unavailable.
- The Gemini key must be named `GEMINI_API_KEY` (now it is, in `.env`). **Confirmed live on 4 Dec** (M-05, M-08 answered by Gemini, no fallback).
- **Model:** `gemini-3.8-flash` returned 503 "high demand" all night, so set `GEMINI_MODEL=gemini-3.5-flash-lite` (in `.env`, and on the host). It handles the whole tool loop.
- **Fixed (4 Dec):** Gemini 3 rejects a replayed function call without a `thoughtSignature` (HTTP 400); flash-lite returns none, so `_with_signature` adds Google's documented placeholder. The OpenRouter model sometimes names the argument `requête`: `_run_tool` now accepts it (before, every search ran empty and Vera answered "introuvable").

### Keeping the free quotas (4 Dec)
- **Per-provider daily budget:** `VERA_DAILY_CALLS` (45) now applies to Gemini and OpenRouter separately, since their free quotas are separate. A call that fails (denied, rate limited, down, network) is refunded: it used no quota.
- **Cooldown instead of retrying:** after Gemini refuses (access denied 1 h, rate limited 5 min, down 2 min, network 1 min), the next questions skip it and go straight to OpenRouter. No wasted seconds, no repeated failures.
- **Tavily monthly cap:** `TAVILY_MONTHLY_CALLS` (900, plan is ~1,000). Cached searches cost nothing; past the cap `chercher_web` tells the model to use Wikipedia.
- **See it:** `cd backend && .venv/Scripts/python manage.py api_usage` prints calls today per provider, searches this month and any cooldown (reads the cache only, calls no API). `python tools/make_voice.py --quota` shows ElevenLabs characters left (needs a key allowed to read its subscription; otherwise it says unavailable).
- **ElevenLabs guard:** `make_voice.py ... --dry-run` lists the lines and character cost; a real run stops before spending anything if the cost exceeds what is left.
- **Tests never spend a key:** `.env` is not loaded under `manage.py test`. (Before, one test reached the live Gemini API with the real key.)
- Provider tests use mocked responses.

### Agreed design for the page (still to build)
- Vera *is* the AI: no sparkles. (The "no chatbot window" rule was dropped on 4 Dec: the user asked for the "Parler à Vera" chat above. The "no robot" rule too: the user asked for the robot that flies into the launcher, below.) A 4th tool **"Enquête externe"** (key 4) turns a card over; the search `steps` appear one by one; **source slips** slide onto the table with a seal.
- **"Demander à l'archiviste"** line (`/`), drag a fiche onto it, or select words on a card → "Vérifier ceci"; always 3 suggested questions. Answers in Vera's typed subtitles, cited fiches light up. Buttons "En faire un indice" (the visitor's question becomes a finding to review) and "Contester" (re-check, stricter).
- **One feedback language everywhere**, never colour alone: corroboré = mint full seal ✓ + chime; à nuancer = light orange half seal; contredit = orange broken seal ✕, card shakes once, the wrong field underlined ("Fiche : 2022 → Sources : 2023"), buzz; introuvable = grey dashed empty seal; non vérifiable = hatched; non étayé = Vera's sentence crossed out ("Je retire cette affirmation"). First occurrence theatrical, later ones compact; reduced motion = fades only; aria-live announcements.
- Fun: "guess first" (ça tient / ça cloche) before each reveal, a dossier of collected sources in the épilogue, a badge when "Contester" catches Vera.
- Live answers are text only (no ElevenLabs quota, and the browser voice would sound like another person). On `503 vera_unavailable`, show saved results with their date ("Les archives externes sont fermées cette nuit").

### Next for Vera
1. Pre-check script over the 60 checkable fiches → saved JSON (resumable; the free quota spreads it over days unless OpenRouter credit is added).
2. The rest of the agreed design: the "Enquête externe" tool on the table (card turns over, slips land next to it), drag a fiche onto the question line, "Vérifier ceci" on selected words, "En faire un indice", "Contester", guess-first, the dossier in the épilogue, field underline and card shake on "contredit".
