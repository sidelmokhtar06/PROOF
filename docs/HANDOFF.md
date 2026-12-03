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
| `backend/detective/engine.py` | Generic engine (plain Python). Rules: `RequiredField`, `UniqueKey`, `Consistency`. Recalculates the value from the records instead of adding up deltas, and supports `exclude` and `include` effects. |
| `backend/proof/subject.py` | **The adapter**, the only subject-specific file: the museum result "Réussites exposées · Salle Santé" (`salle_sante_exposees`) and its 4 rules, worded in French. Records come from `proof/data/salle_sante.json` with a scenario applied, or live from the national app if `PROOF_SOURCE_URL` is set (it must return `[{id, fields}]`). |
| `backend/proof/data/salle_sante.json` | The 21 records (clean) + 5 replayable scenarios (`propre`, `doublon`, `donnee_manquante`, `incoherence`, `complet`). Same data as the page. |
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

**Result checked:** "Salle Santé : **18** réussites exposées".
- **Rule:** count the records whose `statut` is `"exposée"`.
- **Record fields:** `titre, annee, source, statut, vitrine, depuis`.
- **Data:** 21 records, MR-011 to MR-068 (the full list is `BASE` in `frontend/prototype/index.html`). 18 are exposée. Not counted:
  - MR-038: en réserve, no display case;
  - MR-057: en réserve, but sits in display case S-18;
  - MR-064: retirée.

### Planted anomalies and expected findings

| Finding | Type | Records | Effect if confirmed | Rule |
|---|---|---|---|---|
| F-001 | duplicate | MR-031 "Vaccin à ARN messager" / MR-047 "Vaccin ARN messager", both 2020, NEJM | exclude MR-047 → −1 | same *normalised* title + same year. Normalising = lower-case, remove accents, remove small words (a, de, du, des, la, le, les, l, d, en, et, au, aux, par, pour, contre, un, une) |
| F-002 | inconsistent | MR-049, year 2051 | exclude → −1 | year must be within 2006–2046 |
| F-003 | inconsistent | MR-057, en réserve but in case S-18 since 12/11/2046 | **include → +1** | "en réserve" must not have a display case |
| F-004 | missing_value | MR-060, no year and no source | exclude → −1 | a counted record needs a year and a source |

- **Look-alikes that must NOT be flagged:** MR-044 (Vaccin antipaludique R21, 2023) and MR-068 (Vaccin universel contre la grippe, 2039). Their titles start with the same word, but the year and source differ. Show them as "cleared".
- **Numbers:** confirming everything gives 18 − 3 + 1 = **16**. Depending on decisions, the possible range is **15 to 19**.
- **Clean dataset** (`CLEAN_FIX` in the page) fixes the four anomalies and gives **no findings**. Use it to prove PROOF doesn't invent problems.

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
| **I. Ouverture** | Dark room. A museum label; the "18" fades in, then flickers. "Les souvenirs du futur s'effacent. À vous de vérifier ce chiffre." Buttons: "Ouvrir l'enquête" / "Aller directement au verdict" (fast demo path). |
| **II. L'affaire** | Three beats timed to Vera's voice: 21 cards appear; the 3 not exposed drop away; the rule leads to 18; then the visitor is invited to examine the records. The scene does not reveal the number of findings or mark suspect cards. |
| **III. La salle** | The 21 cards are dealt onto a table, headed "Examinez les fiches." Three tools in a bottom dock (keys 1–3):<br>• **Lampe UV**: dark table, a lamp follows the pointer, missing fields glow as hidden ink (missing_value);<br>• **Confronter**: tap one card and then another, or drag one onto another, for a full-screen comparison row by row (duplicate; look-alikes are explained as "similaire ≠ doublon");<br>• **Chronologie**: cards line up on a 2000–2056 timeline in exposée / réserve / retirée lanes, with a hatched "hors période" zone after 2046 (inconsistent).<br>Each clue found shows a full-width "02 / 04" banner and fills a slot in the header. "Un indice" gives a hint; "Révéler le reste" lets PROOF reveal the rest. |
| **IV. La reconstitution** | A big rolling counter applies each finding (18 → 17 → 16 → 17 → 16), then a ruler shows the range from 15 to 19. |
| **V. Le verdict** | One finding at a time: the evidence cards with the relevant fields highlighted, the impact, Confirmer / Rejeter / Besoin d'infos, suggested justifications, a required written justification and reviewer name, and **hold to stamp** (800 ms). A big stamp lands on the cards. |
| **VI. Épilogue** | Shows the original value and the value after the visitor's verdicts, the investigation status, and a summary of each decision with its justification and reviewer. A clue score and the full event log follow. Buttons: replay, revoir les verdicts, try the other dataset. |

### Visual identity
"A museum at night under a forensic UV lamp." Dark only, by design.
- Background `#07060b`, panels `#0f0d16`/`#171420`.
- Paper index cards `#ebe6da` with dark ink `#1c1925`.
- **Violet `#9a80ff`** = your light and your actions.
- **Fluorescent orange `#ff6b3d`** = a clue.
- **Mint `#7fe0b0`** = verified.
- Fonts: **Big Shoulders Display** for big uppercase headings and numbers; **IBM Plex Sans** for text; **IBM Plex Mono** for IDs, labels and small caps.
- Motion: `cubic-bezier(.16,1,.3,1)`, a chapter title card between scenes, cards dealt in. `prefers-reduced-motion` is respected.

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
2. ✅ **Museum backend: done** (3 Dec, evening). 24 tests pass. How it maps to the BGH brief:
   - *consulter les données sources ou la règle* → `GET /api/investigations/{id}/sources/` (all 21 records, `counted`, counting rule in words) + `formula`;
   - *rejouer un cas d'incohérence et comparer* → `POST /api/investigations/` with a `scenario`; compare `original_value` with `proposed_value` / `current_value`;
   - *accepter ou laisser à vérifier, choix et motif consultables* → `POST /api/findings/{id}/review/` (reason required), `GET /api/investigations/{id}/history/`, `GET /api/investigations/`.

   Original plan, kept for reference: rewrite `backend/proof/subject.py` for the museum data in §3:
   - `RequiredField` for `annee` and `source`;
   - `UniqueKey` on a derived `titre_norm` + `annee` (compute `titre_norm` in the adapter, since `UniqueKey` compares exact values), with `similar_on` the first word of the title for the look-alikes;
   - `Consistency` for the 2006–2046 date range;
   - `Consistency` with `include` for "en réserve with a display case".

   Then update `contracts/mock/*.json` and the tests. Add the text fields the page uses (kind, why it matters, highlighted fields, cleared look-alikes, suggested reasons) to the contract.
3. **Connect the page to the API.** Keep the single-file page (don't rewrite it in React overnight). Add a small layer that uses `GET/POST /api/...` when available and the built-in data otherwise. Send verdicts to the review endpoint and the log to history, so they survive a reload.
4. **`docs/INTEGRATION.md`** for the national-app teammate:
   - where the app shows the chosen salle's real result and a "Vérifier avec PROOF" button that links to us with the result key;
   - one endpoint from their side, `GET /api/proof/records?result=...` returning `[{id, fields}]`.

   For one real salle, get the exact result key, displayed label and value, calculation rule, complete source records, field meanings, and accepted values before replacing the demo. If possible, also get one known clean example and examples of data issues. Agree on the endpoint and mapping with the national-app teammate. The current page still has an embedded Salle Santé fixture and its own rules; the museum adapter and page API integration are not done. Keep subject specific mapping in `subject.py` and keep the page on the shared investigation contract.
5. **Deploy early.** API: Render, Railway or PythonAnywhere (`gunicorn config.wsgi`). Page: any static host (Netlify, Vercel, GitHub Pages).
6. **Jury material:**
   - a README section explaining where the 18 comes from and the three cases;
   - a 3-minute demo script (with "Aller directement au verdict" as a backup);
   - a screen recording in case the network fails.
7. Fill in `docs/NIGHT_DECISIONS.md` and the A/B names in `TEAM_PLAN.md`.

Idea agreed earlier, not started: a general `verify(result, source_records, validation_rules)` with rules declared in config, and a second small dataset (reservations) to prove PROOF works on any subject. The current backend reservations demo can serve as that second dataset.
