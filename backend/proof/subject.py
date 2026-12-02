"""THE ADAPTER: the only subject-specific file. Rewrite this on event night.

1. get_records(): turn the subject's models into [{"id", "fields"}]
2. RESULTS: the numbers the main app shows, and how they're computed
3. RULES: the checks for each result (with human wording for the UI)

Prep version: illustrative "event reservations" domain, data matches contracts/mock/.
"""
from detective import Consistency, RequiredField, ResultDef, UniqueKey

CAPACITY = 25


def _r(id, ref, name, status="active", created_at="2026-12-01T09:00:00Z"):
    return {"id": id, "fields": {"ref": ref, "name": name, "status": status, "created_at": created_at}}


# Demo data: 15 reservations, 2 cancelled, 1 duplicate (R-104/R-109),
# 1 "similar but distinct" (R-112: same name, different ref -> must NOT be flagged).
SAMPLE_RECORDS = [
    _r("R-101", "BK-2201", "M. Ould Ahmed", created_at="2026-12-01T08:15:00Z"),
    _r("R-102", "BK-2205", "F. Sy", created_at="2026-12-01T08:40:12Z"),
    _r("R-103", "BK-2219", "K. Ba", created_at="2026-12-01T09:05:30Z"),
    _r("R-104", "BK-2231", "A. Diallo", created_at="2026-12-01T10:02:11Z"),
    _r("R-105", "BK-2233", "S. Mint Salem", created_at="2026-12-01T10:30:00Z"),
    _r("R-106", "BK-2234", "O. Kane", status="cancelled", created_at="2026-12-01T11:00:45Z"),
    _r("R-107", "BK-2236", "H. Camara", created_at="2026-12-01T11:20:00Z"),
    _r("R-108", "BK-2237", "N. Traoré", created_at="2026-12-01T12:05:09Z"),
    _r("R-109", "BK-2231", "A. Diallo", created_at="2026-12-01T10:02:11Z"),
    _r("R-110", "BK-2238", "Y. Sow", created_at="2026-12-01T13:10:00Z"),
    _r("R-111", "BK-2239", "B. Ould Cheikh", created_at="2026-12-01T14:22:31Z"),
    _r("R-112", "BK-2240", "A. Diallo", created_at="2026-12-01T15:40:00Z"),
    _r("R-113", "BK-2241", "L. Ndiaye", status="cancelled", created_at="2026-12-01T16:00:00Z"),
    _r("R-114", "BK-2242", "E. Fall", created_at="2026-12-01T16:45:18Z"),
    _r("R-115", "BK-2244", "D. Mint Ely", created_at="2026-12-01T17:30:00Z"),
]


def get_records():
    """Event night: replace with e.g. [{"id": f"R-{o.pk}", "fields": {...}} for o in Model.objects.all()]."""
    return [dict(r, fields=dict(r["fields"])) for r in SAMPLE_RECORDS]


RESULTS = {
    "available_places": ResultDef(
        key="available_places",
        label="Available places",
        unit="places",
        source_name="reservations",
        counts_record=lambda r: r["fields"].get("status") == "active",
        compute=lambda counted: CAPACITY - len(counted),
        formula=lambda counted, v: f"Capacity {CAPACITY} − active reservations {len(counted)} = {v}",
    ),
}

RULES = {
    "available_places": [
        RequiredField(
            "ref", id="CHK-REQ-REF",
            label="Every reservation has a booking reference",
            rule_text="field 'ref' must not be empty",
            why_it_matters="A reservation without a reference can't be traced or checked.",
            suggested_action="Find the booking reference, or exclude the record if it isn't a real booking.",
        ),
        UniqueKey(
            "ref", similar_on=("name",), id="CHK-UNIQUE-REF",
            label="No booking reference is counted twice",
            rule_text="field 'ref' must be unique among counted records",
            why_it_matters="One real place is shown as taken. A visitor could be told the event is fuller than it is.",
            suggested_action="Check that the reference is a single booking, then exclude the extra record.",
        ),
        Consistency(
            lambda f: f.get("status") != "cancelled", needs=("status",), id="CHK-CANCELLED",
            label="Cancelled reservations are not counted",
            rule_text="status = 'cancelled' ⇒ excluded from count",
            why_it_matters="A cancelled booking still blocks a place that is actually free.",
            suggested_action="Confirm the cancellation, then exclude the record.",
        ),
    ],
}
