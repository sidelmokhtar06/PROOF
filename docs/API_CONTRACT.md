# PROOF — API Contract

**Version: v1.2 (Musée du Futur 2046, all six salles — real fiches)**. Every example below is a real response, saved in `contracts/mock/`.

Rules: snake_case fields · ISO-8601 timestamps · IDs are strings · both people agree before any change · update `contracts/mock/` in the same commit.

Base URL: `VITE_API_URL` (e.g. `http://localhost:8000/api`)

> Simplification vs. blueprint: evidence records are **embedded** in the investigation response, and `review` returns the full updated investigation. That means fewer endpoints, fewer integration bugs, and the UI just re-renders.

---

## Endpoints

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/results/` | — | `Result[]`, the results displayed in the main app: one per salle, Salle 1 first (`results.json`) |
| GET | `/scenarios/?result_key=…` | — | `Scenario[]`, the data cases that can be replayed for that result (default Salle 1, `scenarios.json`). Other salles: `propre` only |
| GET | `/investigations/` | — | Every investigation, newest first, with status, result and number reviewed (`investigations.json`) |
| POST | `/investigations/` | `{ "result_key": "salle_sante_fiches", "scenario": "doublon" }` (`scenario` optional) | `201 Investigation` (`investigation.json`) |
| GET | `/investigations/{id}/` | — | `Investigation` |
| GET | `/investigations/{id}/sources/` | — | All source records with `counted: true/false`, plus the counting rule in words (`sources.json`) |
| POST | `/findings/{id}/review/` | `{ "decision": "confirmed" \| "rejected" \| "needs_info", "reason": "string (required)", "reviewer": "string" }` | `200 Investigation` (recalculated) |
| GET | `/investigations/{id}/history/` | — | `Event[]` (oldest first) |
| POST | `/vera/ask/` | `{ "question": "string (1–500 chars)", "fiche_id": "M-07", "scenario": "complet" }` (`fiche_id` and `scenario` optional; with `scenario`, Vera checks the fiche **as that replay shows it**, e.g. M-03 without its sources, M-14 labelled "Technologie existante"; unknown scenario: `400 invalid_input`) | `200 VeraAnswer` (`vera_ask.json`). `503 vera_unavailable` when both AI providers or search can't be reached: show saved results instead. Rate-limited per **visit** (header `X-Proof-Visitor: <random id>`, else per IP; `VERA_RATE`, default 30/hour, `429`), plus a daily AI budget for everyone (`VERA_DAILY_CALLS`, default 45 model calls). Checks saved ahead of time (`manage.py vera_precheck`) answer their exact question instantly; when the AI can't be reached on a fiche with a saved check, that check comes back with `fallback: true` instead of a 503. Questions with obvious email addresses or phone numbers are rejected. With `Accept: application/x-ndjson` the answer **streams**, one JSON event per line: `{"type":"start"}`, then `thinking` `{turn}`, `provider_fallback` `{from_provider, to_provider, reason}` when Gemini switches to OpenRouter, `search` `{tool, input}`, `step` `{tool, input, results, ms}` as Vera works, and last `{"type":"answer","answer":VeraAnswer}` or `{"type":"error","error":{code,message}}`. The same question on the same fiche is answered from a 6-hour cache (`cached: true`) |
| GET | `/vera/checks/` | optional `?ids=M-01,M-07&scenario=complet` | `200 {"checks": {"M-07": VeraAnswer}}` (`vera_checks.json`). What Vera already knows about each fiche, **never calls the AI**: the checks saved ahead of time, replaced by the same check (`La fiche M-07 est-elle exacte ?`) asked live in the last 6 hours by any visitor. Every entry has `cached: true`. With `scenario`, a saved check is left out when the replay changes the fiche's title, date or level (its sources are not evidence, so removing them keeps the check). Fiches the code answers by itself are never listed: no date (nothing to confront), or dates in the future whatever level the fiche claims (`not_checkable`, no AI call; the same in `/vera/ask/`, where it wins over any saved or cached answer). The page reads it once when you hover a card on the table. Projections are not listed: the page knows they are `not_checkable` from their `niveau`. |

Errors (any endpoint):
```json
{ "error": { "code": "not_found | invalid_input | cannot_check | vera_unavailable", "message": "Human-readable text" } }
```

---

## Shapes

### Result
```json
{ "key": "salle_sante_fiches", "label": "Nombre de fiches · Salle 1 — Médecine et santé humaine", "value": 20, "unit": "fiches",
  "verification": { "status": "needs_attention", "investigation_id": "INV-001", "checked_at": "..." } }
```
`verification` is `null` if the result was never checked.

### Investigation
See the full example in [`contracts/mock/investigation.json`](../contracts/mock/investigation.json).

| Field | Type | Notes |
|---|---|---|
| `id` | string | `INV-001` |
| `created_at` | datetime | |
| `status` | enum | `verified_by_checks` · `needs_attention` · `inconclusive` |
| `result` | object | `key, label, unit, original_value, current_value, proposed_value, formula` |
| `result.proposed_value` | number | Value if **all pending + confirmed** findings were corrected. Computed by the backend, never hardcoded. |
| `result.current_value` | number | Value after **confirmed** findings only. |
| `result.formula` | string | Plain-language formula with the real numbers |
| `source` | object | `name, records_considered, records_counted, rule_version, scenario` |
| `checks[]` | array | `id, label, rule_text, status (passed\|flagged\|not_applicable), finding_ids[]` |
| `findings[]` | array | see below |
| `records[]` | array | Evidence records: `id, fields{}, finding_ids[]` |

### Finding
| Field | Type | Notes |
|---|---|---|
| `id` | string | `INV-001-F-001` (prefixed with the investigation ID so `/findings/{id}/review/` is unambiguous). Treat it as opaque; show `title`, not the ID. |
| `type` | enum | `missing_value` · `duplicate` · `inconsistent` · `invalid_value` |
| `title` | string | Short, human |
| `explanation` | string | What was detected |
| `why_it_matters` | string | Real-world effect |
| `suggested_action` | string | What the reviewer should check |
| `rule_id` | string | Matches a `checks[].id` |
| `record_ids` | string[] | Never empty. **No finding without evidence.** |
| `impact_if_confirmed` | number | Signed delta on the result (e.g. `-1`). `0` for a finding that makes a record untrustworthy without changing the number (e.g. a wrong certainty level). |
| `fields` | string[] | The fields that break the rule (highlight them in the evidence) |
| `context_ids` | string[] | "Similar but distinct" records: shown as cleared, never flagged |
| `suggested_reasons` | object | `{confirmed: [...], rejected: [...], needs_info: [...]}` ready-made reasons for the review form |
| `review` | object | `status (pending\|confirmed\|rejected\|needs_info), reason, reviewer, reviewed_at` |

### Event (history)
```json
{ "id": "EV-004", "at": "2026-12-04T02:14:00Z", "type": "finding_reviewed",
  "message": "F-001 confirmed by Reviewer: same booking ref, same timestamp.",
  "finding_id": "F-001" }
```
`type` ∈ `investigation_started` · `checks_completed` · `finding_created` · `finding_reviewed` · `result_recalculated`

The history is **append-only**. The original data is never overwritten.

---

### Scenario
```json
{ "key": "doublon", "label": "Doublon", "description": "M-18 est une seconde saisie de M-07…", "default": false }
```
Result keys, one per salle: `salle_sante_fiches` (Salle 1, 17), `salle_technologie_fiches` (19), `salle_environnement_fiches` (17), `salle_espace_fiches` (18), `salle_societe_fiches` (16), `salle_energie_fiches` (17). The numbers are what each passport seal declares; on the real data PROOF counts the same and finds nothing.

Only Salle 1 has replays. For any other salle, `scenario` must be omitted or `propre`, otherwise `400 invalid_input`.

Salle 1 keys: `propre` (the 17 real fiches, no finding) · `doublon` · `donnee_manquante` · `incoherence` · `complet` (every problem, default: a replay where the salle counts 20; the museum's seal and the truth are 17). If the backend has `PROOF_SOURCE_URL`, a `live` scenario (the national app's real data) comes first and is the default. Replays never change the number in `/results/`: that one only follows the default data.

### VeraAnswer (`/vera/ask/`)
Vera (the AI) searches by herself; the **code** decides what holds. Fields:
- `strength` (when `corroborated`): `strong` (a reference or press source, or two independent sites, for every date) or `weak` ("source faible"). Otherwise `null`.
- `status`: `corroborated` · `to_qualify` (one year off) · `contradicted` · `not_found` · `not_checkable` (projection/scenario, the AI isn't called) · `unsupported` (Vera said it, no quote on a page she read backs it). Computed by the code: for a fiche, the weakest of its `dates`.
- `model_status`: what the AI proposed (`null` if not called). When it differs from `status`, the code overruled the AI: show it.
- `answer`: Vera's text (2 sentences max, French by default).
- `evidence[]`: `claim`, `quote` (only the words really on the page), `quote_found`, `quote_trimmed` (the AI's quote went further than the page), `on_topic` (the quote, or the page right around it, names the fiche's achievement: a true sentence about something else proves nothing), `url`, `domain`, `source_quality` (`reference` · `press` · `other`), `fiche_year`, `source_year`.
- `dates[]` (fiche only): `{year, status, evidence (index or null), source_year, strength}` for each year in the fiche's `date`. A source year more than one year off is `contradicted` only if the AI also says so (a later event on the same topic, like a prize, is not a contradiction); otherwise `unsupported`.
- `steps[]`: the searches, in order: `{tool, input, results, ms}`. For the "Vera cherche…" log on screen.
- `question`, `fiche_id`, `model`, `checked_at`, `cached` (from the cache or a saved check: no AI call), `fallback` (the live check failed; this is the fiche's saved check).

An AI answer never changes a count or a finding. How Vera behaves: `backend/proof/vera_instructions.md`.

## Changelog
- **v1.5** (4 Dec): optional `scenario` on `/vera/ask/` and `/vera/checks/`; the code answers fiches with no date or with future dates. Addition only.
- **v1.4** (4 Dec): `GET /vera/checks/` (Vera's notes on each fiche, no AI call). Addition only.
- **v1.3** (event night): `POST /vera/ask/` (JSON or streamed NDJSON, `cached`, `fallback`, `strength`, `on_topic`), Vera searches online (Wikipedia, web, cited pages) and the code checks her quotes and dates. Addition only.
- **v1.2** (event night): every salle can be checked. `/results/` returns six results (Salle 1 unchanged, first); `/scenarios/` takes an optional `result_key`. Additions only.
- **v1.1** (event night): records are now the national app's **real fiches** (Salle 1, M-01…M-17, fields `salle, periode, titre, date, niveau, format, sources[]`). `result_key` renamed `salle_sante_exposees` → `salle_sante_fiches`; rule IDs `CHK-FICHE-COMPLETE`, `CHK-FICHE-UNIQUE`, `CHK-PERIODE`, `CHK-NIVEAU-PERIODE`, `CHK-SOURCE-FAIT`. Same shapes. Findings can have `impact_if_confirmed: 0`.
- **v1** (event night): museum subject. New: `/scenarios/`, `GET /investigations/`, `/investigations/{id}/sources/`, `source.scenario`, finding `fields`, `context_ids`, `suggested_reasons`. Additions only: nothing was removed or renamed.
- v0: prep version, reservations example domain.
- v0.1 (**proposed by A, B to confirm**): finding IDs are globally unique (`INV-001-F-001`), because `F-001` exists in every investigation. Same shape, so the mocks still work. `current_value` / `proposed_value` are recomputed from the records, never by summing `impact_if_confirmed`. `cannot_check` errors return HTTP 422.
