"""Engine tests. Run: python -m unittest detective.tests (or ./manage.py test)."""
import unittest

from detective import Consistency, RequiredField, ResultDef, UniqueKey, investigate

CAPACITY = 10
TEXT = dict(why_it_matters="w", suggested_action="s")

RESULT = ResultDef(
    key="free", label="Free places", unit="places", source_name="bookings",
    counts_record=lambda r: r["fields"].get("status") == "active",
    compute=lambda counted: CAPACITY - len(counted),
    formula=lambda counted, v: f"{CAPACITY} - {len(counted)} = {v}",
)
RULES = [
    RequiredField("ref", id="CHK-REQ", label="has ref", rule_text="ref not empty", **TEXT),
    UniqueKey("ref", similar_on=("name",), id="CHK-UNIQ", label="unique ref", rule_text="ref unique", **TEXT),
    Consistency(lambda f: f.get("paid") is not False, needs=("status",),
                id="CHK-PAID", label="unpaid counted", rule_text="counted => paid", **TEXT),
]


def rec(id, ref, name="X", status="active", **extra):
    return {"id": id, "fields": {"ref": ref, "name": name, "status": status, **extra}}


CLEAN = [rec("R1", "A", "Ann"), rec("R2", "B", "Bob"), rec("R3", "C", status="cancelled")]


def run(records, reviews=None):
    return investigate(records, RESULT, RULES, reviews)


class CleanData(unittest.TestCase):
    def test_no_findings_and_verified(self):
        inv = run(CLEAN)
        self.assertEqual(inv["findings"], [])
        self.assertEqual(inv["records"], [])
        self.assertEqual(inv["status"], "verified_by_checks")
        self.assertEqual({c["status"] for c in inv["checks"]}, {"passed"})
        r = inv["result"]
        self.assertEqual((r["original_value"], r["current_value"], r["proposed_value"]), (8, 8, 8))
        self.assertEqual(inv["source"], {"name": "bookings", "records_considered": 3,
                                         "records_counted": 2, "rule_version": "v1"})


class Duplicate(unittest.TestCase):
    def setUp(self):
        self.records = CLEAN + [rec("R4", "A", "Ann")]

    def test_flagged_with_evidence_and_impact(self):
        inv = run(self.records)
        [f] = inv["findings"]
        self.assertEqual((f["id"], f["type"], f["rule_id"]), ("F-001", "duplicate", "CHK-UNIQ"))
        self.assertEqual(f["record_ids"], ["R1", "R4"])
        self.assertEqual(f["impact_if_confirmed"], 1)
        self.assertEqual(f["review"]["status"], "pending")
        self.assertEqual(inv["status"], "needs_attention")
        r = inv["result"]
        self.assertEqual((r["original_value"], r["current_value"], r["proposed_value"]), (7, 7, 8))

    def test_confirm_recalculates(self):
        inv = run(self.records, {"F-001": {"status": "confirmed", "reason": "same booking"}})
        self.assertEqual(inv["result"]["current_value"], 8)
        self.assertEqual(inv["result"]["original_value"], 7)
        self.assertEqual(inv["source"]["records_counted"], 2)
        self.assertEqual(inv["status"], "verified_by_checks")

    def test_reject_keeps_value(self):
        inv = run(self.records, {"F-001": {"status": "rejected", "reason": "two people"}})
        r = inv["result"]
        self.assertEqual((r["current_value"], r["proposed_value"]), (7, 7))
        self.assertEqual(inv["status"], "verified_by_checks")

    def test_needs_info_stays_open(self):
        inv = run(self.records, {"F-001": {"status": "needs_info", "reason": "?"}})
        self.assertEqual(inv["status"], "needs_attention")
        self.assertEqual(inv["result"]["proposed_value"], 7)  # only pending + confirmed

    def test_cancelled_duplicate_is_not_flagged(self):
        inv = run(CLEAN + [rec("R4", "A", status="cancelled")])
        self.assertEqual(inv["findings"], [])


class SimilarButDistinct(unittest.TestCase):
    def test_same_name_different_ref_not_flagged(self):
        inv = run(CLEAN + [rec("R4", "D", "Ann")])
        self.assertEqual(inv["findings"], [])

    def test_shown_as_context_next_to_a_real_duplicate(self):
        inv = run(CLEAN + [rec("R4", "A", "Ann"), rec("R5", "D", "Ann")])
        [f] = inv["findings"]
        self.assertNotIn("R5", f["record_ids"])
        evidence = {r["id"]: r["finding_ids"] for r in inv["records"]}
        self.assertEqual(evidence, {"R1": ["F-001"], "R4": ["F-001"], "R5": []})


class MissingValue(unittest.TestCase):
    def test_counted_record_without_ref(self):
        inv = run(CLEAN + [rec("R4", "  ")])
        [f] = inv["findings"]
        self.assertEqual((f["type"], f["record_ids"], f["impact_if_confirmed"]), ("missing_value", ["R4"], 1))

    def test_uncounted_record_without_ref_is_ignored(self):
        self.assertEqual(run(CLEAN + [rec("R4", None, status="cancelled")])["findings"], [])


class ConsistencyRule(unittest.TestCase):
    def test_counted_but_unpaid(self):
        inv = run(CLEAN + [rec("R4", "D", paid=False)])
        [f] = inv["findings"]
        self.assertEqual((f["type"], f["rule_id"], f["impact_if_confirmed"]), ("inconsistent", "CHK-PAID", 1))

    def test_not_counted_scope_includes_record(self):
        rule = Consistency(lambda f: f["status"] != "paid", scope="not_counted",
                           id="C", label="paid but not counted", rule_text="paid => counted", **TEXT)
        inv = investigate(CLEAN + [rec("R4", "D", status="paid")], RESULT, [rule])
        [f] = inv["findings"]
        self.assertEqual(f["impact_if_confirmed"], -1)


class Overlap(unittest.TestCase):
    def test_two_findings_on_same_record_count_once(self):
        # R4 is both a duplicate of R1 and unpaid: confirming both must remove it once, not twice.
        records = CLEAN + [rec("R4", "A", "Ann", paid=False)]
        inv = run(records, {"F-001": {"status": "confirmed"}, "F-002": {"status": "confirmed"}})
        self.assertEqual(len(inv["findings"]), 2)
        self.assertEqual(inv["result"]["current_value"], 8)


class Inconclusive(unittest.TestCase):
    def test_missing_field_makes_check_not_applicable(self):
        records = [{"id": "R1", "fields": {"status": "active"}}]
        inv = run(records)
        statuses = {c["id"]: c["status"] for c in inv["checks"]}
        self.assertEqual(statuses["CHK-REQ"], "not_applicable")
        self.assertEqual(inv["status"], "inconclusive")


class StableIds(unittest.TestCase):
    def test_rerun_gives_same_finding_ids(self):
        records = CLEAN + [rec("R4", "A"), rec("R5", "")]
        self.assertEqual([f["id"] for f in run(records)["findings"]],
                         [f["id"] for f in run(records, {"F-001": {"status": "confirmed"}})["findings"]])



class NewOptions(unittest.TestCase):
    """normalize / similar_if on UniqueKey, several fields on RequiredField, wording hooks."""
    RES = ResultDef(key="n", label="n", unit="items", source_name="s",
                    counts_record=lambda r: True, compute=len, formula=lambda c, v: str(v))

    def test_normalized_duplicate_and_lookalike(self):
        rule = UniqueKey("title", "year", normalize={"title": lambda s: s.lower().replace("-", " ")},
                         similar_if=lambda a, b: a["title"][:3] == b["title"][:3],
                         id="U", label="u", rule_text="u", title="Twice", **TEXT)
        recs = [{"id": "A", "fields": {"title": "Re-Use", "year": "1"}},
                {"id": "B", "fields": {"title": "re use", "year": "1"}},
                {"id": "C", "fields": {"title": "Re-Do", "year": "2"}}]
        [f] = investigate(recs, self.RES, [rule])["findings"]
        self.assertEqual((f["title"], f["record_ids"], f["context_ids"]), ("Twice", ["A", "B"], ["C"]))
        self.assertEqual((f["fields"], f["impact_if_confirmed"]), (["title", "year"], -1))

    def test_required_fields_one_finding_per_record(self):
        rule = RequiredField("a", "b", id="R", label="r", rule_text="r",
                             explain=lambda r: f"{r['id']} incomplete",
                             suggested_reasons={"confirmed": ["ok"]}, **TEXT)
        recs = [{"id": "X", "fields": {"a": "", "b": None}}, {"id": "Y", "fields": {"a": "1", "b": ""}},
                {"id": "Z", "fields": {"a": "1", "b": "2"}}]
        fs = investigate(recs, self.RES, [rule])["findings"]
        self.assertEqual([(f["record_ids"], f["fields"]) for f in fs], [(["X"], ["a", "b"]), (["Y"], ["b"])])
        self.assertEqual((fs[0]["explanation"], fs[0]["suggested_reasons"]), ("X incomplete", {"confirmed": ["ok"]}))

    def test_required_field_when_and_empty_list(self):
        rule = RequiredField("sources", when=lambda f: f["level"] == "fact", id="S", label="s", rule_text="s", **TEXT)
        recs = [{"id": "A", "fields": {"level": "fact", "sources": []}},
                {"id": "B", "fields": {"level": "guess", "sources": []}},
                {"id": "C", "fields": {"level": "fact", "sources": ["x"]}}]
        [f] = investigate(recs, self.RES, [rule])["findings"]
        self.assertEqual((f["record_ids"], f["impact_if_confirmed"]), (["A"], -1))

    def test_flag_only_rule_never_changes_the_value(self):
        rules = [Consistency(lambda f: f["ok"], adjusts_count=False, id="C", label="c", rule_text="c", **TEXT),
                 RequiredField("a", adjusts_count=False, id="R", label="r", rule_text="r", **TEXT)]
        recs = [{"id": "A", "fields": {"ok": False, "a": ""}}, {"id": "B", "fields": {"ok": True, "a": "1"}}]
        fs = investigate(recs, self.RES, rules)["findings"]
        self.assertEqual([f["impact_if_confirmed"] for f in fs], [0, 0])
        done = investigate(recs, self.RES, rules, {f["id"]: {"status": "confirmed"} for f in fs})
        self.assertEqual((done["result"]["current_value"], done["status"]), (2, "verified_by_checks"))


if __name__ == "__main__":
    unittest.main()
