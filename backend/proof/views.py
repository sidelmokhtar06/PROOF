"""Endpoints from docs/API_CONTRACT.md. Responses must match contracts/mock/*.json in shape."""
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from detective import REVIEW_STATUSES, investigate

from .models import Investigation, iso
from .subject import RESULTS, RULES, get_records


def error(code, message, status):
    return Response({"error": {"code": code, "message": message}}, status=status)


def not_found(what):
    return error("not_found", f"{what} not found.", 404)


@api_view(["GET"])
def results(request):
    out = []
    for key, result in RESULTS.items():
        latest = Investigation.objects.filter(result_key=key).order_by("-created_at", "-id").first()
        if latest:
            inv = latest.run()
            value = inv["result"]["current_value"]
            verification = {"status": inv["status"], "investigation_id": inv["id"], "checked_at": inv["created_at"]}
        else:
            value = investigate(get_records(), result, RULES[key])["result"]["original_value"]
            verification = None
        out.append({"key": key, "label": result.label, "value": value, "unit": result.unit,
                    "verification": verification})
    return Response(out)


@api_view(["POST"])
@transaction.atomic
def create_investigation(request):
    key = request.data.get("result_key")
    if key not in RESULTS:
        return error("invalid_input", f"Unknown result_key. Expected one of: {', '.join(RESULTS)}.", 400)
    records = get_records()
    if not records:
        return error("cannot_check", "There is no source data to check.", 422)

    inv = Investigation.objects.create(id=Investigation.next_id(), result_key=key, records=records)
    body = inv.run()
    label = RESULTS[key].label
    inv.log("investigation_started", f"Verification of '{label}' started.")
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
def history(request, inv_id):
    inv = Investigation.objects.filter(pk=inv_id).first()
    if not inv:
        return not_found("Investigation")
    return Response([e.to_json() for e in inv.events.all()])
