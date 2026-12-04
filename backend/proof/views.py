"""Endpoints from docs/API_CONTRACT.md. Responses must match contracts/mock/*.json in shape."""
import hashlib
import json
import queue
import re
import threading

from django.core.cache import cache
from django.db import transaction
from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework.decorators import api_view, renderer_classes, throttle_classes
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from detective import REVIEW_STATUSES, investigate

from . import vera
from .models import Investigation, iso
from .subject import COUNTING_RULE, RESULT_KEY, RESULTS, RULES, get_records, scenario_list


def error(code, message, status):
    return Response({"error": {"code": code, "message": message}}, status=status)


def not_found(what):
    return error("not_found", f"{what} not found.", 404)


@api_view(["GET"])
def results(request):
    out = []
    for key, result in RESULTS.items():
        try:
            records, default = get_records(key)  # what the app shows today; replays don't change it
        except (OSError, ValueError) as e:
            return error("cannot_check", f"The national app's data could not be read: {e}", 422)
        latest =(Investigation.objects.filter(result_key=key, scenario=default)
                  .order_by("-created_at", "-id").first())
        if latest:
            inv = latest.run()
            value = inv["result"]["current_value"]
            verification = {"status": inv["status"], "investigation_id": inv["id"], "checked_at": inv["created_at"]}
        else:
            value = investigate(records, result, RULES[key])["result"]["original_value"]
            verification = None
        out.append({"key": key, "label": result.label, "value": value, "unit": result.unit,
                    "verification": verification})
    return Response(out)


@api_view(["GET"])
def scenarios(request):
    """The data cases that can be replayed (clean, duplicate, missing value, inconsistency, all).
    `?result_key=` picks the salle (default Salle 1); the other salles only have their real data."""
    key = request.query_params.get("result_key", RESULT_KEY)
    if key not in RESULTS:
        return error("invalid_input", f"Unknown result_key. Expected one of: {', '.join(RESULTS)}.", 400)
    return Response(scenario_list(key))


@api_view(["GET", "POST"])
@transaction.atomic
def investigations(request):
    if request.method == "GET":
        # Every investigation, newest first: past decisions and their reasons stay consultable.
        out = []
        for inv in Investigation.objects.order_by("-created_at", "-id"):
            body = inv.run()
            out.append({"id": inv.id, "created_at": body["created_at"], "status": body["status"],
                        "scenario": inv.scenario, "result": body["result"],
                        "reviewed": sum(f["review"]["status"] != "pending" for f in body["findings"]),
                        "findings": len(body["findings"])})
        return Response(out)

    key = request.data.get("result_key")
    if key not in RESULTS:
        return error("invalid_input", f"Unknown result_key. Expected one of: {', '.join(RESULTS)}.", 400)
    try:
        records, scenario = get_records(key, request.data.get("scenario"))
    except KeyError:
        names = ", ".join(s["key"] for s in scenario_list(key))
        return error("invalid_input", f"Unknown scenario for this result. Expected one of: {names}.", 400)
    except (OSError, ValueError) as e:
        return error("cannot_check", f"The national app's data could not be read: {e}", 422)
    if not records:
        return error("cannot_check", "There is no source data to check.", 422)

    inv = Investigation.objects.create(id=Investigation.next_id(), result_key=key, records=records,
                                       scenario=scenario)
    body = inv.run()
    label = RESULTS[key].label
    inv.log("investigation_started", f"Verification of '{label}' started (data: {scenario}).")
    counts = {s: sum(c["status"] == s for c in body["checks"]) for s in ("passed", "flagged", "not_applicable")}
    summary = ", ".join(f"{n} {s.replace('_', ' ')}" for s, n in counts.items() if n)
    inv.log("checks_completed", f"{len(body['checks'])} checks completed: {summary}.")
    for f in body["findings"]:
        inv.log("finding_created", f"{f['title']}: {f['explanation']}", f["id"])
    return Response(body, status=201)


@api_view(["GET"])
def get_investigation(request, inv_id):
    inv = Investigation.objects.filter(pk=inv_id).first()
    return Response(inv.run()) if inv else not_found("Investigation")


@api_view(["POST"])
@transaction.atomic
def review_finding(request, finding_id):
    # Finding IDs embed their investigation: "INV-001-F-001".
    inv = Investigation.objects.select_for_update().filter(pk=finding_id.rsplit("-F-", 1)[0]).first()
    before = inv.run() if inv else None
    if not before or finding_id not in {f["id"] for f in before["findings"]}:
        return not_found("Finding")

    decision = request.data.get("decision")
    reason = (request.data.get("reason") or "").strip()
    reviewer = (request.data.get("reviewer") or "").strip() or "Reviewer"
    if decision not in REVIEW_STATUSES or decision == "pending":
        return error("invalid_input", "decision must be confirmed, rejected or needs_info.", 400)
    if not reason:
        return error("invalid_input", "A reason is required.", 400)

    inv.reviews[finding_id] = {"status": decision, "reason": reason, "reviewer": reviewer,
                               "reviewed_at": iso(timezone.now())}
    inv.save(update_fields=["reviews"])
    after = inv.run()

    inv.log("finding_reviewed", f"{finding_id} {decision.replace('_', ' ')} by {reviewer}: {reason}", finding_id)
    old, new = before["result"]["current_value"], after["result"]["current_value"]
    if old != new:
        r = after["result"]
        inv.log("result_recalculated", f"{r['label']}: {old} → {new} {r['unit']}. {r['formula']}", finding_id)
    return Response(after)


@api_view(["GET"])
def sources(request, inv_id):
    """Every source record of the investigation and whether the rule counts it: where the number comes from."""
    inv = Investigation.objects.filter(pk=inv_id).first()
    if not inv:
        return not_found("Investigation")
    body, result = inv.run(), RESULTS[inv.result_key]
    flagged = {r["id"]: r["finding_ids"] for r in body["records"]}
    return Response({
        "result": body["result"],
        "counting_rule": COUNTING_RULE.get(inv.result_key, ""),
        "scenario": inv.scenario,
        "records": [{"id": r["id"], "fields": r["fields"], "counted": result.counts_record(r),
                     "finding_ids": flagged.get(r["id"], [])} for r in inv.records],
    })


class NDJSONRenderer(JSONRenderer):
    """Lets the page ask for the live stream (Accept: application/x-ndjson); errors still come as one JSON object."""
    media_type = "application/x-ndjson"


VISITOR_ID = re.compile(r"[A-Za-z0-9-]{8,64}")


class VisitorThrottle(ScopedRateThrottle):
    """Per visit, not per IP: at the event everyone shares one wifi address, and behind a host's proxy every
    visitor can look the same. The page sends a random id per visit (X-Proof-Visitor); without it, the IP.
    The real cap on spending is the daily AI budget (vera.DAILY_CALLS)."""

    def get_ident(self, request):
        visit = request.headers.get("X-Proof-Visitor", "")
        return "visit:" + visit if VISITOR_ID.fullmatch(visit) else super().get_ident(request)


@api_view(["POST"])
@renderer_classes([JSONRenderer, NDJSONRenderer])
@throttle_classes([VisitorThrottle])
def vera_ask(request):
    """Ask Vera to verify something online. Optional `fiche_id` (M-07…) to check one fiche.
    Order: answer cache → check saved ahead of time → live search. If the live search fails on a fiche
    that has a saved check, that check is returned with `fallback: true`."""
    question = str(request.data.get("question") or "").strip()
    fiche_id = request.data.get("fiche_id") or None
    scenario = request.data.get("scenario") or None
    if not vera.valid_scenario(scenario):
        return error("invalid_input", "Unknown scenario.", 400)
    if not question or len(question) > 500:
        return error("invalid_input", "question is required (500 characters max).", 400)
    if vera.contains_personal_contact(question):
        return error("invalid_input", "Questions cannot include email addresses or phone numbers.", 400)
    if fiche_id and not vera.fiche_by_id(fiche_id):
        return not_found("Fiche")
    key = _vera_key(fiche_id, question, scenario)
    stream = "application/x-ndjson" in request.headers.get("Accept", "")
    known = None if vera.code_says(fiche_id, scenario) else cache.get(key) or vera.saved_answer(fiche_id, question, scenario)
    if known:  # instant, no AI call
        known = {**known, "cached": True}
        return _ndjson(iter([{"type": "answer", "answer": known}])) if stream else Response(known)
    if stream:
        return _ndjson(_vera_events(question, fiche_id, key, scenario))
    try:
        body = vera.answer(question, fiche_id, scenario=scenario)
    except vera.VeraUnavailable as e:
        fallback = _fallback(fiche_id, scenario)
        return Response(fallback) if fallback else error("vera_unavailable", f"Vera can't search right now: {e}", 503)
    cache.set(key, body, VERA_CACHE_SECONDS)
    return Response(body)


vera_ask.cls.throttle_scope = "vera"
VERA_CACHE_SECONDS = 6 * 3600


def _vera_key(fiche_id, question, scenario=None):
    """The same question on the same fiche shares one answer, unless the replay changes that fiche."""
    fid = f"{fiche_id}@{scenario}" if scenario and fiche_id and vera.replay_changes_check(fiche_id, scenario) else fiche_id
    return "vera:" + hashlib.sha256(f"{fid}|{vera.norm(question)}".encode()).hexdigest()


@api_view(["GET"])
def vera_checks(request):
    """What Vera already knows about each fiche, without calling the AI: the checks saved ahead of time,
    overridden by the same check asked live in the last 6 hours (by any visitor). The page reads it once
    so hovering a card can show Vera's notes for free. Optional `?ids=M-01,M-07` and `?scenario=complet`
    (checks of the fiches as that replay shows them)."""
    scenario = request.query_params.get("scenario") or None
    if not vera.valid_scenario(scenario):
        return error("invalid_input", "Unknown scenario.", 400)
    ids = [i for i in request.query_params.get("ids", "").split(",") if i] or         [f["id"] for f in vera.FICHES] + list(vera.PLANTED)
    ids = [i for i in ids if vera.fiche_by_id(i)][:200]
    checks = {i: a for i, a in vera.saved_checks().items() if i in ids and vera.saved_answer(i, None, scenario)}
    keys = {i: _vera_key(i, vera.precheck_question(i), scenario) for i in ids}
    live = cache.get_many(list(keys.values()))
    for i in ids:
        a = None if vera.code_says(i, scenario) else live.get(keys[i])
        if a:
            checks[i] = a
    return Response({"checks": {i: {**a, "cached": True} for i, a in checks.items()}})


def _fallback(fiche_id, scenario=None):
    saved = vera.saved_answer(fiche_id, None, scenario)
    return {**saved, "cached": True, "fallback": True} if saved else None


def _ndjson(events):
    """One JSON event per line, sent as soon as it happens (the page shows Vera's searches live)."""
    lines = (json.dumps(e, ensure_ascii=False) + "\n" for e in events)
    res = StreamingHttpResponse(lines, content_type="application/x-ndjson; charset=utf-8")
    res["Cache-Control"] = "no-cache"
    res["X-Accel-Buffering"] = "no"  # proxies (nginx, Render) must not hold the stream back
    return res


def _vera_events(question, fiche_id, key, scenario=None):
    """start → thinking / search / step … → answer (or error). Vera runs in a thread; events come through a queue."""
    events = queue.Queue()

    def fail(message):
        fallback = _fallback(fiche_id, scenario)
        events.put({"type": "answer", "answer": fallback} if fallback else
                   {"type": "error", "error": {"code": "vera_unavailable", "message": message}})

    def work():
        try:
            body = vera.answer(question, fiche_id, on_event=events.put, scenario=scenario)
            cache.set(key, body, VERA_CACHE_SECONDS)
            events.put({"type": "answer", "answer": body})
        except vera.VeraUnavailable as e:
            fail(f"Vera can't search right now: {e}")
        except Exception:  # never leave the page waiting
            fail("Vera hit an unexpected error.")
        finally:
            events.put(None)

    threading.Thread(target=work, daemon=True).start()
    yield {"type": "start"}
    while (event := events.get()) is not None:
        yield event


@api_view(["GET"])
def history(request, inv_id):
    inv = Investigation.objects.filter(pk=inv_id).first()
    if not inv:
        return not_found("Investigation")
    return Response([e.to_json() for e in inv.events.all()])
