# PROOF — API Contract

**Version: v0 (prep, illustrative domain)** · Re-freeze as **v1** on event night with real field names.

Rules: snake_case fields · ISO-8601 timestamps · IDs are strings · both people agree before any change · update `contracts/mock/` in the same commit.

Base URL: `VITE_API_URL` (e.g. `http://localhost:8000/api`)

> Simplification vs. blueprint: evidence records are **embedded** in the investigation response, and `review` returns the full updated investigation. That means fewer endpoints, fewer integration bugs, and the UI just re-renders.

---

## Endpoints

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/results/` | — | `Result[]`, the results displayed in the main app |
| POST | `/investigations/` | `{ "result_key": "available_places" }` | `201 Investigation` |
| GET | `/investigations/{id}/` | — | `Investigation` |
| POST | `/findings/{id}/review/` | `{ "decision": "confirmed" \| "rejected" \| "needs_info", "reason": "string (required)", "reviewer": "string" }` | `200 Investigation` (recalculated) |
| GET | `/investigations/{id}/history/` | — | `Event[]` (oldest first) |

Errors (any endpoint):
```json
{ "error": { "code": "not_found | invalid_input | cannot_check", "message": "Human-readable text" } }
```

---

## Shapes

### Result
```json
{ "key": "available_places", "label": "Available places", "value": 12, "unit": "places",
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
| `source` | object | `name, records_considered, records_counted, rule_version` |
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
| `impact_if_confirmed` | number | Signed delta on the result (e.g. `+1`) |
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

## Changelog
- v0: prep version, reservations example domain.
- v0.1 (**proposed by A, B to confirm**): finding IDs are globally unique (`INV-001-F-001`), because `F-001` exists in every investigation. Same shape, so the mocks still work. `current_value` / `proposed_value` are recomputed from the records, never by summing `impact_if_confirmed`. `cannot_check` errors return HTTP 422.
