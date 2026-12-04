# 0001. Gemini provider failover for Vera

**Date**: 2026-12-03
**Status**: Implemented (2026-12-03); live Gemini smoke test pending

## Summary

Vera will use Gemini first and OpenRouter as a backup when a provider rejects a request or becomes unavailable. This reduces reliance on one provider, while keeping the existing evidence checks and answer format. Both services remain free tier only, so this improves resilience but cannot guarantee that live research is always available.

## Context

Vera currently sends every model request to OpenRouter using the NVIDIA free model. A reproduced M-08 question received HTTP 429 from OpenRouter, while the local API and the application’s daily call budget were available. Recommended questions can work from saved results, but new questions depend on a live provider.

The user wants to keep model use free and has selected Gemini as the primary provider with OpenRouter as backup. A Gemini key is present locally under a label the backend does not recognize. Its validity and project access have not been verified. Google free tier limits are project based, so a second free provider reduces single provider failures but does not remove rate limits.

> ⚠️ Premise note: Free provider failover cannot guarantee availability. If both services are limited, Vera must fall back to a saved check or report that live research is unavailable.

## Requirements

**User stories**:
* As a visitor, I want Vera to continue checking a fiche when one AI provider is unavailable, so that one provider’s rate limit does not end my investigation.
* As a visitor, I want to know when Vera changes provider, so that the transition is clear.

**Acceptance criteria**:
* **AC-1**: With a configured Gemini key and a working Gemini API, Vera uses Gemini first and returns the existing `VeraAnswer` shape.
* **AC-2**: On a Gemini 401, 403, 429, network failure, timeout, or 5xx response, Vera records the failure category and switches to OpenRouter once for that question. A malformed request such as HTTP 400 does not trigger failover.
* **AC-3**: After switching providers, Vera stays on the backup for the rest of that question and does not switch back or retry the failed provider.
* **AC-4**: In the NDJSON stream, Vera emits one provider fallback event before using OpenRouter. The page shows a short notice. The final answer event and `VeraAnswer` shape remain unchanged.
* **AC-5**: If both providers fail, Vera returns a saved check when one is available for the fiche. Otherwise it returns `vera_unavailable`.
* **AC-6**: Existing evidence validation, date comparison, source ratings, and deterministic findings remain unchanged. AI output never changes a count or finding.
* **AC-7**: The backend enforces a 40 second total provider deadline, within the existing 45 second browser timeout. The shared daily model call cap remains in force, each provider attempt consumes it, and no unbounded retry is made.
* **AC-8**: Vera rejects obvious email addresses and phone numbers before sending a question to either provider. Provider logs contain the provider and failure category, but never the question or an API key.
* **AC-9**: Provider behavior is covered by tests using mocked HTTP responses. The tests do not require or expose live API keys.

## Options considered

### Option 1: Keep OpenRouter and precheck more answers

This keeps the current integration and expands the saved checks used when live research is down. It is the smallest change and the most predictable demo path, but it does not help with arbitrary questions. (basis: `backend/proof/data/vera_checks.json` and `docs/API_CONTRACT.md`)

**Pros**:
* No new provider integration or credential handling.
* Saved checks work without a live model call.

**Cons**:
* Visitors still cannot ask questions outside the saved set when OpenRouter is rate limited.
* Prechecking more fiches consumes the same provider quota.

### Option 2: Replace OpenRouter with Gemini

This sends all live requests to Gemini and removes the current OpenRouter dependency. It is simple at runtime, but a Gemini project limit or access error would still stop live research. (basis: Gemini API rate limits are project based, https://aistudio.google.com/docs/rate-limits)

**Pros**:
* One provider path and one primary credential.
* Gemini 3.8 Flash supports function calling and has a free inference tier listed. (basis: https://aistudio.google.com/docs/models/gemini-3.8-flash)

**Cons**:
* It replaces one possible rate limit with another.
* The locally configured Gemini key has not been validated, and this project previously saw a Gemini project access error.

### Option 3: Gemini primary with OpenRouter fallback

This uses Gemini first, then switches to OpenRouter for the current question after a provider failure. Both remain free tier only. (basis: existing provider configuration in `backend/proof/vera.py`, plus bounded provider failover)

**Pros**:
* A single provider rate limit need not stop live research.
* Existing saved checks remain the final fallback.
* No new paid service is introduced.

**Cons**:
* Both free providers can be unavailable or rate limited.
* The backend must translate Gemini function calls into Vera’s existing internal tool loop.
* The key and project access still require a human setup check.

### Option 4: Use a paid provider with a fallback

A paid model or tier can offer higher limits, but adds spending and billing setup. It is not selected because the user chose free services only. (basis: user choice and provider rate limit documentation)

**Pros**:
* More capacity may be available than on free tiers.
* It can reduce interruptions when properly configured.

**Cons**:
* It introduces a cost and a billing risk.
* It still needs bounded error handling and saved checks.

## Decision

**Chosen option**: Option 3: Gemini primary with OpenRouter fallback.

Use the native Gemini `generateContent` API with `gemini-3.8-flash` as the primary model, and keep the current OpenRouter model as the secondary provider. Normalize Gemini function calls into Vera’s existing tool loop. Switch once per question for provider access failures, rate limits, network errors, timeouts, and server errors. Keep the final answer and evidence validation contract unchanged.

**Implementation skills**: None detected.

## Rationale

A second provider directly addresses the failure observed in the live OpenRouter request without replacing the evidence checking code. Keeping OpenRouter as a backup also preserves the existing path if Gemini is unavailable or the new key lacks access. Gemini’s native API avoids relying on Google’s beta compatibility layer and supports the custom function calls Vera needs. (basis: `backend/proof/vera.py`; https://aistudio.google.com/docs/function-calling; https://aistudio.google.com/docs/openai)

Free tier service limits remain an accepted risk. The selected design therefore retains saved checks and makes no promise that either provider will always be reachable. Google’s rate limits apply by project, and the OpenRouter documentation distinguishes provider and platform limits. (basis: https://aistudio.google.com/docs/rate-limits; https://openrouter.ai/docs/api_reference/limits)

## Feature design

**Data model sketch**:

No database changes. Provider choice and failover state exist only for the lifetime of one Vera question. Existing cache and saved check storage remain unchanged.

**State transitions**:

`Gemini primary` → `OpenRouter fallback` → `answer`

If both providers fail, the request ends with a saved check when available, otherwise `vera_unavailable`. The request never switches back to Gemini.

**API surface**:

| Endpoint | Method | Key inputs | Key outputs | Auth | Key errors |
|---|---|---|---|---|---|
| `/vera/ask/` | POST | Existing `question`, optional `fiche_id` | Existing JSON `VeraAnswer`; NDJSON gains `provider_fallback` event `{type, from_provider, to_provider, reason}` before the existing final answer event | Existing public endpoint | Existing `invalid_input`, `not_found`, `rate_limited`, `vera_unavailable` |

The fallback event’s `reason` is a safe category such as `rate_limited`, `access_denied`, `timeout`, or `provider_unavailable`. It must not include the upstream response body, question, or secret. No new fields are added to `VeraAnswer`.

**Value sourcing**:

| Action | Value produced or displayed | Source |
|---|---|---|
| Choose initial provider | Gemini when `GEMINI_API_KEY` is configured, otherwise the available configured provider | Backend environment configuration |
| Choose fallback provider | OpenRouter after a qualifying Gemini failure; selection remains fixed for the question | Request scoped provider state |
| Emit fallback notice | Provider names and safe failure category | Normalized provider error |
| Return an answer | Existing `VeraAnswer` fields and evidence, including the model used | Existing `vera.answer` processing, selected provider model, and deterministic evidence checks |
| Return saved result after two failures | Saved result and `fallback: true` | Existing saved checks in `backend/proof/data/vera_checks.json` |
| Enforce local usage cap | Shared daily model call count | Existing `VERA_DAILY_CALLS` cache counter |
| Reject personal details | Input rejection before any external model call | Server side checks for obvious email and phone patterns |

**Key invariants**:
* Provider credentials are read only by the backend and never logged or returned to the browser.
* Gemini is primary when configured; a missing Gemini key skips it and records a safe configuration category before using OpenRouter.
* Failover happens at most once per question and remains on the selected backup.
* 401, 403, 429, network errors, timeouts, and 5xx responses permit failover. Invalid request errors do not.
* Both providers use the same shared daily cap. Failed attempts count toward the cap.
* Provider calls share a 40 second total deadline, leaving time for the existing 45 second browser timeout to receive the final answer or error.
* Existing user rate limits, cache keys, evidence checks, date comparison, and deterministic count rules do not change.
* No visitor question containing an obvious email address or phone number is sent to either provider.

**Security model**:

The endpoint remains public and keeps its existing per visit rate limit. `GEMINI_API_KEY` and `OPENROUTER_API_KEY` are server side secrets. Logs may contain provider names, status codes, and failure categories only. No raw question, provider response body, or key is logged. Questions containing obvious personal contact details are rejected before contacting either provider.

**Configuration required**:
* `GEMINI_API_KEY`: Gemini API key, configured on the backend only.
* `GEMINI_MODEL`: defaults to `gemini-3.8-flash`.
* `OPENROUTER_API_KEY`: existing OpenRouter fallback key.
* `VERA_MODEL`: existing OpenRouter fallback model.
* `VERA_DAILY_CALLS`: existing shared daily cap, unchanged.

**Critical test scenarios**:
* Gemini success with tool calls returns the current answer shape and passes through existing evidence validation, verifies **AC-1**, **AC-6**.
* Gemini 429 then OpenRouter success switches once, emits a notice, and stays on OpenRouter, verifies **AC-2**, **AC-3**, **AC-4**.
* Gemini 401 or 403 records the category and tries OpenRouter; HTTP 400 does not, verifies **AC-2**.
* Both providers fail with a saved fiche check returns the saved answer; without one returns `vera_unavailable`, verifies **AC-5**.
* Provider calls remain within the 40 second backend deadline and shared daily cap, verifies **AC-7**.
* Email and phone inputs cause no provider call, and logs contain neither those inputs nor credentials, verifies **AC-8**.
* Mocked adapter and stream tests run without any live keys, verifies **AC-9**.

## Build plan

No delivery approach is recorded in project guidance. Use small end to end slices, preserving the existing answer contract.

* [x] Add a Gemini native API adapter and normalize its function call and function response messages for Vera’s current tool loop, satisfies **AC-1**, **AC-6**.
* [x] Add request scoped Gemini to OpenRouter failover, safe error categories, shared call accounting, and saved answer behavior, satisfies **AC-2**, **AC-3**, **AC-5**, **AC-7**.
* [x] Add the NDJSON fallback event, update the page notice and API contract, satisfies **AC-4**.
* [x] Add server side personal contact checks and safe provider logging, satisfies **AC-8**.
* [x] Add mocked provider, failover, stream, privacy, and regression tests; all run without live keys, satisfies **AC-9**.

## Consequences

**Positive**:
* One provider’s temporary limit no longer immediately ends every uncached question.
* Existing deterministic validation and response shapes remain stable.

**Negative / tradeoffs**:
* Free Gemini and OpenRouter can both impose limits, so this is not guaranteed uptime.
* Gemini requests are subject to project based free tier limits. Google’s free tier terms may use prompts to improve its products.
* A second adapter and failover path add code and testing responsibility.

**Neutral**:
* The Gemini key must be configured as `GEMINI_API_KEY` in the backend environment. The current local label `Gemini API Key` is not read by the backend.
* The implementation can be tested with mocked responses, but a live Gemini smoke test still requires a valid key and project access.
* No database migration or new package is required.

## Follow-up

* [ ] Rename the local Gemini environment variable to `GEMINI_API_KEY` without sharing or committing its value.
* [ ] Confirm in Google AI Studio that the key’s project has Gemini API access and free tier capacity. This key has not been tested by the assistant.
* [ ] Run a live M-08 check and confirm that a provider switch is visible with the real provider configuration.

## References

**Project sources**:
* `docs/HANDOFF.md` §5, secrets stay in the backend environment and personal details must not be sent to outside services.
* `backend/proof/vera.py`, current OpenRouter model loop, search tools, and evidence checks.
* `docs/API_CONTRACT.md`, current Vera answer and NDJSON stream contract.

**Practices & standards**:
* Bounded provider failover, one switch per request, no retry loop.
* Server side secret handling and safe error logging.

**Links**:
* Gemini 3.8 Flash model card and capabilities: https://aistudio.google.com/docs/models/gemini-3.8-flash
* Gemini function calling: https://aistudio.google.com/docs/function-calling
* Gemini project rate limits: https://aistudio.google.com/docs/rate-limits
* OpenRouter rate limits: https://openrouter.ai/docs/api_reference/limits
