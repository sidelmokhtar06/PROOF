"""Generic verification engine. Plain Python, no Django.

It knows nothing about the subject. It works on:
    records = [{"id": "R-101", "fields": {...}}, ...]
and a ResultDef that says which records count and how the number is computed.

Values are never patched with deltas: every value (original / current / proposed)
is recomputed from the records, with the fixes of the relevant findings applied.
So two findings touching the same record can never double-count.
"""
from dataclasses import dataclass, field
from typing import Any, Callable

REVIEW_STATUSES = ("pending", "confirmed", "rejected", "needs_info")
PENDING_REVIEW = {"status": "pending", "reason": None, "reviewer": None, "reviewed_at": None}


class CannotCheck(Exception):
    """Raised by a rule when the data doesn't let it run (e.g. the field doesn't exist)."""


@dataclass
class ResultDef:
    key: str
    label: str
    unit: str
    source_name: str
    counts_record: Callable[[dict], bool]          # record -> is it counted?
    compute: Callable[[list], float]               # counted records -> value
    formula: Callable[[list, float], str]          # (counted, value) -> plain-language formula
    rule_version: str = "v1"


@dataclass
class Issue:
    """One problem found by a rule. `exclude`/`include` say how to fix the count if confirmed."""
    type: str
    title: str
    explanation: str
    record_ids: list
    exclude: list = field(default_factory=list)
    include: list = field(default_factory=list)
    context_ids: list = field(default_factory=list)  # shown as evidence, not flagged
    fields: list = field(default_factory=list)       # the fields that break the rule


def is_empty(value: Any) -> bool:
    if isinstance(value, (list, tuple, dict, set)):
        return not value
    return value is None or (isinstance(value, str) and not value.strip())


def _require_field(records, name):
    if records and not any(name in r["fields"] for r in records):
        raise CannotCheck(f"No record has a '{name}' field.")


class Rule:
    """Base rule. Optional wording hooks, so an adapter can speak the subject's language:
    title: str shown as the finding title · explain: callable(record or group) -> str
    suggested_reasons: {"confirmed": [...], "rejected": [...], "needs_info": [...]} for the review form.
    adjusts_count: False for a problem that makes a record untrustworthy without changing the
    number (e.g. a wrong label): the finding is still reviewed, but its impact is 0.
    """
    type = ""

    def __init__(self, id, label, rule_text, why_it_matters, suggested_action,
                 title=None, explain=None, suggested_reasons=None, adjusts_count=True):
        self.id, self.label, self.rule_text = id, label, rule_text
        self.adjusts_count = adjusts_count
        self.why_it_matters, self.suggested_action = why_it_matters, suggested_action
        self.title, self.explain_fn = title, explain
        self.suggested_reasons = suggested_reasons or {}

    def check(self, records: list, counted: list) -> list:
        raise NotImplementedError

    def fix(self, kind, ids):
        """The exclude/include effect of an issue, or none for a flag-only rule."""
        return {kind: ids} if self.adjusts_count else {}


class RequiredField(Rule):
    """A counted record must have every field in `field_names` filled. Fix: stop counting it.
    One issue per record, listing all its missing fields.
    `when(fields) -> bool`: only check the records it accepts (e.g. "a verified fact needs a source")."""
    type = "missing_value"

    def __init__(self, *field_names, when=None, **text):
        super().__init__(**text)
        self.field_names, self.when = field_names, when

    def check(self, records, counted):
        for f in self.field_names:
            _require_field(records, f)
        issues = []
        for r in counted:
            if self.when and not self.when(r["fields"]):
                continue
            missing = [f for f in self.field_names if is_empty(r["fields"].get(f))]
            if missing:
                text = (self.explain_fn(r) if self.explain_fn
                        else f"{r['id']} is counted but has no {' or '.join(repr(f) for f in missing)}.")
                issues.append(Issue(self.type, self.title or f"Missing {', '.join(missing)}", text,
                                    record_ids=[r["id"]], fields=missing, **self.fix("exclude", [r["id"]])))
        return issues


class UniqueKey(Rule):
    """No two counted records may share the same key. Fix: keep the first, stop counting the rest.

    `normalize`: {field: fn} applied before comparing (e.g. ignore accents and small words).
    `similar_on`: records sharing these fields but with a different key are attached as
    "similar but distinct" context evidence (shown, never flagged).
    `similar_if(fields_a, fields_b) -> bool`: same idea, with a custom test.
    """
    type = "duplicate"

    def __init__(self, *key_fields, similar_on=(), normalize=None, similar_if=None, **text):
        super().__init__(**text)
        self.fields, self.similar_on = key_fields, similar_on
        self.normalize, self.similar_if = normalize or {}, similar_if

    def _key(self, r):
        return tuple(self.normalize.get(f, lambda v: v)(r["fields"].get(f)) for f in self.fields)

    def _similar(self, a, b):
        if self.similar_if:
            return self.similar_if(a["fields"], b["fields"])
        return bool(self.similar_on) and all(a["fields"].get(f) == b["fields"].get(f) for f in self.similar_on)

    def check(self, records, counted):
        for f in self.fields:
            _require_field(records, f)
        groups = {}
        for r in counted:
            key = self._key(r)
            if not any(is_empty(v) for v in key):  # empty keys are RequiredField's job
                groups.setdefault(key, []).append(r)
        issues = []
        for key, group in groups.items():
            if len(group) < 2:
                continue
            ids = [r["id"] for r in group]
            shared = ", ".join(f"{f} {v}" for f, v in zip(self.fields, key))
            similar = [r["id"] for r in counted if r["id"] not in ids and self._similar(r, group[0])]
            text = (self.explain_fn(group) if self.explain_fn
                    else f"{_join(ids)} share {shared} and were {'both' if len(ids) == 2 else 'all'} counted.")
            issues.append(Issue(
                self.type, self.title or "Same record counted more than once", text,
                record_ids=ids, context_ids=similar, fields=list(self.fields), **self.fix("exclude", ids[1:])))
        return issues


class Consistency(Rule):
    """Every record in `scope` must satisfy `predicate(fields)`.

    scope="counted":     a counted record breaks the rule -> fix: stop counting it.
    scope="not_counted": an uncounted record breaks the rule -> fix: count it.
    """
    type = "inconsistent"

    def __init__(self, predicate, scope="counted", needs=(), **text):
        super().__init__(**text)
        self.predicate, self.scope, self.needs = predicate, scope, needs
        self.explain = self.explain_fn or (lambda r: f"{r['id']} breaks the rule: {self.rule_text}.")

    def check(self, records, counted):
        for f in self.needs:
            _require_field(records, f)
        counted_ids = {r["id"] for r in counted}
        in_scope = counted if self.scope == "counted" else [r for r in records if r["id"] not in counted_ids]
        fix = "exclude" if self.scope == "counted" else "include"
        return [
            Issue(self.type, self.title or self.label, self.explain(r), record_ids=[r["id"]],
                  fields=list(self.needs), **self.fix(fix, [r["id"]]))
            for r in in_scope if not self.predicate(r["fields"])
        ]


def _join(ids):
    return ids[0] if len(ids) == 1 else ", ".join(ids[:-1]) + " and " + ids[-1]


def investigate(records, result: ResultDef, rules, reviews=None, finding_prefix="F-"):
    """Run every rule and return the investigation body (without id / created_at).

    `reviews`: {finding_id: review dict}. Re-running with the same records and new reviews
    is how recalculation works, so pass the same records snapshot every time.
    """
    reviews = reviews or {}

    def counted_with(issues):
        exclude = {i for issue in issues for i in issue.exclude}
        include = {i for issue in issues for i in issue.include}
        return [r for r in records
                if (r["id"] in include or result.counts_record(r)) and r["id"] not in exclude]

    def value_with(issues):
        return result.compute(counted_with(issues))

    original_counted = counted_with([])
    original_value = result.compute(original_counted)

    checks, findings, issues_by_finding = [], [], {}
    for rule in rules:
        check = {"id": rule.id, "label": rule.label, "rule_text": rule.rule_text,
                 "status": "passed", "finding_ids": []}
        try:
            issues = rule.check(records, original_counted)
        except CannotCheck:
            check["status"] = "not_applicable"
            issues = []
        for issue in issues:
            fid = f"{finding_prefix}{len(findings) + 1:03d}"
            issues_by_finding[fid] = issue
            check["finding_ids"].append(fid)
            findings.append({
                "id": fid,
                "type": issue.type,
                "title": issue.title,
                "explanation": issue.explanation,
                "why_it_matters": rule.why_it_matters,
                "suggested_action": rule.suggested_action,
                "rule_id": rule.id,
                "record_ids": issue.record_ids,
                "fields": issue.fields,
                "context_ids": issue.context_ids,
                "suggested_reasons": rule.suggested_reasons,
                "impact_if_confirmed": value_with([issue]) - original_value,
                "review": {**PENDING_REVIEW, **reviews.get(fid, {})},
            })
        if check["finding_ids"]:
            check["status"] = "flagged"
        checks.append(check)

    def issues_where(statuses):
        return [issues_by_finding[f["id"]] for f in findings if f["review"]["status"] in statuses]

    current_counted = counted_with(issues_where({"confirmed"}))
    current_value = result.compute(current_counted)

    if any(f["review"]["status"] in ("pending", "needs_info") for f in findings):
        status = "needs_attention"
    elif any(c["status"] == "not_applicable" for c in checks):
        status = "inconclusive"
    else:
        status = "verified_by_checks"

    # Evidence: every flagged or context record, in source order.
    flagged_in = {}
    for f in findings:
        for rid in f["record_ids"]:
            flagged_in.setdefault(rid, []).append(f["id"])
    shown = set(flagged_in) | {rid for i in issues_by_finding.values() for rid in i.context_ids}
    evidence = [{"id": r["id"], "fields": r["fields"], "finding_ids": flagged_in.get(r["id"], [])}
                for r in records if r["id"] in shown]

    return {
        "status": status,
        "result": {
            "key": result.key,
            "label": result.label,
            "unit": result.unit,
            "original_value": original_value,
            "current_value": current_value,
            "proposed_value": value_with(issues_where({"pending", "confirmed"})),
            "formula": result.formula(current_counted, current_value),
        },
        "source": {
            "name": result.source_name,
            "records_considered": len(records),
            "records_counted": len(current_counted),
            "rule_version": result.rule_version,
        },
        "checks": checks,
        "findings": findings,
        "records": evidence,
    }
