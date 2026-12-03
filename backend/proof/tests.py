import json

from django.conf import settings
from django.test import TestCase

MOCKS = settings.BASE_DIR.parent / "contracts" / "mock"
KEY = "salle_sante_fiches"
# The other salles and the number of fiches their passport seal declares (content PDF, 3 Dec 2026).
OTHER_SALLES = {"salle_technologie_fiches": 19, "salle_environnement_fiches": 17, "salle_espace_fiches": 18,
                "salle_societe_fiches": 16, "salle_energie_fiches": 17}


def shape(x):
    """Keys only, recursively: what the frontend depends on."""
    if isinstance(x, dict):
        return {k: shape(v) for k, v in x.items()}
    if isinstance(x, list):
        return [shape(x[0])] if x else []
    return None


def mock(name):
    return json.loads((MOCKS / name).read_text(encoding="utf-8"))


class ApiTests(TestCase):
    def post(self, url, data):
        return self.client.post(url, json.dumps(data), content_type="application/json")

    def result(self, key):
        return next(r for r in self.client.get("/api/results/").json() if r["key"] == key)

    def start(self, scenario=None, key=KEY):
        body = {"result_key": key, **({"scenario": scenario} if scenario else {})}
        res = self.post("/api/investigations/", body)
        self.assertEqual(res.status_code, 201)
        return res.json()

    def review(self, fid, decision, reason="Vérifié en salle."):
        return self.post(f"/api/findings/{fid}/review/",
                         {"decision": decision, "reason": reason, "reviewer": "Régisseuse"})

    def finding(self, inv, rule_id):
        return next(f for f in inv["findings"] if f["rule_id"] == rule_id)

    def test_demo_case_matches_mock(self):
        inv = self.start()
        self.assertEqual(shape(inv), shape(mock("investigation.json")))
        r = inv["result"]
        self.assertEqual((r["original_value"], r["current_value"], r["proposed_value"]), (20, 20, 17))
        self.assertEqual(inv["source"]["scenario"], "complet")
        self.assertEqual(inv["source"]["records_considered"], 20)
        got = {f["rule_id"]: (f["record_ids"], f["impact_if_confirmed"]) for f in inv["findings"]}
        self.assertEqual(got, {
            "CHK-FICHE-COMPLETE": (["M-19"], -1),
            "CHK-FICHE-UNIQUE": (["M-07", "M-18"], -1),
            "CHK-PERIODE": (["M-20"], -1),
            "CHK-NIVEAU-PERIODE": (["M-14"], 0),   # wrong badge: the count is right, the trust is not
            "CHK-SOURCE-FAIT": (["M-03"], 0),
        })
        dup = self.finding(inv, "CHK-FICHE-UNIQUE")
        self.assertEqual(dup["context_ids"], ["M-03"])  # CRISPR look-alike from 2012, never flagged
        self.assertEqual(self.finding(inv, "CHK-FICHE-COMPLETE")["fields"], ["date", "niveau"])
        self.assertEqual(self.client.get(f"/api/investigations/{inv['id']}/").json(), inv)

    def test_scenarios_replay_each_problem(self):
        self.assertEqual(shape(self.client.get("/api/scenarios/").json()), shape(mock("scenarios.json")))
        # Planted fiches inflate the number the app shows; the truth is always the 17 real fiches.
        expect = {"propre": (0, 17), "doublon": (1, 18), "donnee_manquante": (2, 18),
                  "incoherence": (2, 18), "complet": (5, 20)}
        for name, (n, shown) in expect.items():
            inv = self.start(name)
            r = inv["result"]
            self.assertEqual((len(inv["findings"]), r["original_value"], r["proposed_value"]), (n, shown, 17), name)
        self.assertEqual(self.start("propre")["status"], "verified_by_checks")
        bad = self.post("/api/investigations/", {"result_key": KEY, "scenario": "nope"})
        self.assertEqual(bad.json()["error"]["code"], "invalid_input")

    def test_sources_show_every_record_and_the_rule(self):
        inv = self.start()
        src = self.client.get(f"/api/investigations/{inv['id']}/sources/").json()
        self.assertEqual(shape(src), shape(mock("sources.json")))
        self.assertEqual(len(src["records"]), 20)
        self.assertEqual(sum(r["counted"] for r in src["records"]), 20)
        self.assertIn("Salle 1", src["counting_rule"])
        m03 = next(r for r in src["records"] if r["id"] == "M-03")
        self.assertEqual((m03["fields"]["sources"], len(m03["finding_ids"])), ([], 1))

    def test_decisions_recalculate_and_stay_consultable(self):
        inv = self.start()
        dup = self.finding(inv, "CHK-FICHE-UNIQUE")["id"]
        res = self.review(dup, "confirmed", "Même innovation saisie deux fois.")
        self.assertEqual(res.status_code, 200)
        after = res.json()
        self.assertEqual((after["result"]["original_value"], after["result"]["current_value"]), (20, 19))
        self.assertEqual(self.finding(after, "CHK-FICHE-UNIQUE")["review"]["reason"],
                         "Même innovation saisie deux fois.")

        badge = self.finding(inv, "CHK-NIVEAU-PERIODE")["id"]
        after = self.review(badge, "needs_info", "Demander le niveau voulu.").json()
        self.assertEqual(after["result"]["current_value"], 19)  # left to check: no change
        self.assertEqual(after["status"], "needs_attention")

        events = self.client.get(f"/api/investigations/{inv['id']}/history/").json()
        self.assertEqual(shape(events), shape(mock("history.json")))
        types = [e["type"] for e in events]
        self.assertEqual(types[:2], ["investigation_started", "checks_completed"])
        self.assertEqual(types[-3:], ["finding_reviewed", "result_recalculated", "finding_reviewed"])

        listed = self.client.get("/api/investigations/").json()
        self.assertEqual(shape(listed), shape(mock("investigations.json")))
        self.assertEqual((listed[0]["id"], listed[0]["reviewed"], listed[0]["findings"]), (inv["id"], 2, 5))

        result = self.result(KEY)
        self.assertEqual(shape(result), shape(mock("results.json")[0]))
        self.assertEqual(result["value"], 19)
        self.assertEqual(result["verification"]["investigation_id"], inv["id"])

    def test_replayed_scenario_does_not_change_the_app_number(self):
        self.review(self.finding(self.start(), "CHK-FICHE-UNIQUE")["id"], "confirmed")
        self.start("propre")
        self.assertEqual(self.result(KEY)["value"], 19)

    def test_results_before_any_check(self):
        results = self.client.get("/api/results/").json()
        # Salle 1 shows the replay (20); every other salle shows the count its seal declares.
        self.assertEqual({r["key"]: (r["value"], r["verification"]) for r in results},
                         {KEY: (20, None), **{k: (n, None) for k, n in OTHER_SALLES.items()}})
        self.assertEqual(results[0]["key"], KEY)

    def test_errors(self):
        self.assertEqual(self.post("/api/investigations/", {"result_key": "nope"}).json()["error"]["code"],
                         "invalid_input")
        self.assertEqual(self.client.get("/api/investigations/INV-999/").status_code, 404)
        self.assertEqual(self.client.get("/api/investigations/INV-999/sources/").status_code, 404)
        self.assertEqual(self.post("/api/findings/INV-999-F-001/review/", {}).status_code, 404)
        fid = self.start()["findings"][0]["id"]
        self.assertEqual(self.review(fid, "confirmed", " ").status_code, 400)
        self.assertEqual(self.review(fid, "pending", "x").status_code, 400)

    def test_rules_find_nothing_in_the_real_museum(self):
        """All 104 real fiches, salle by salle: PROOF must not invent problems, and every count
        matches the number the salle's seal declares."""
        from detective import investigate
        from proof.subject import FICHES, RESULTS, RULES, SALLE_OF, salle_records
        self.assertEqual(sum(len(salle_records(s["nom"])) for s in SALLE_OF.values()), len(FICHES), 104)
        for key, s in SALLE_OF.items():
            inv = investigate(salle_records(s["nom"]), RESULTS[key], RULES[key])
            self.assertEqual(inv["findings"], [], s["nom"])
            self.assertEqual(inv["result"]["original_value"], s["nombre_fiches"], s["nom"])
            self.assertEqual(inv["status"], "verified_by_checks", s["nom"])

    def test_every_salle_can_be_checked_on_its_real_data(self):
        for key, n in OTHER_SALLES.items():
            inv = self.start(key=key)
            demo = mock("investigation.json")
            self.assertEqual(inv.keys(), demo.keys(), key)
            self.assertEqual((shape(inv["result"]), shape(inv["source"])), (shape(demo["result"]), shape(demo["source"])))
            r = inv["result"]
            self.assertEqual((r["original_value"], r["current_value"], r["proposed_value"]), (n, n, n), key)
            self.assertEqual((inv["source"]["scenario"], inv["findings"], inv["status"]),
                             ("propre", [], "verified_by_checks"), key)
            src = self.client.get(f"/api/investigations/{inv['id']}/sources/").json()
            self.assertEqual(len(src["records"]), n)
            self.assertIn(r["label"].split(" — ")[0].split("· ")[1], src["counting_rule"])
        self.assertEqual(self.result("salle_espace_fiches")["verification"]["status"], "verified_by_checks")
        self.assertEqual(self.result(KEY)["verification"], None)  # checking a salle leaves the others alone

    def test_replays_only_exist_for_salle_1(self):
        self.assertEqual([s["key"] for s in self.client.get("/api/scenarios/?result_key=salle_espace_fiches").json()],
                         ["propre"])
        self.assertEqual(self.client.get("/api/scenarios/").json(),
                         self.client.get(f"/api/scenarios/?result_key={KEY}").json())
        self.assertEqual(self.client.get("/api/scenarios/?result_key=nope").status_code, 400)
        bad = self.post("/api/investigations/", {"result_key": "salle_espace_fiches", "scenario": "doublon"})
        self.assertEqual((bad.status_code, bad.json()["error"]["code"]), (400, "invalid_input"))
        self.assertEqual(self.start("propre", key="salle_espace_fiches")["result"]["original_value"], 18)


class PageDataTests(TestCase):
    """The page keeps its own copy of the data (frontend/prototype/js/data.js, config.js): it must match ours."""

    def page_const(self, html, name):
        import re
        m = re.search(rf"^const {name} = (\[\n.*?\n\]|\{{.*?\}});$", html, re.S | re.M)
        self.assertIsNotNone(m, name)
        body = m.group(1)
        if body.startswith("{"):
            return json.loads(body)
        lines = [ln.strip().rstrip(",") for ln in body.splitlines()[1:-1]]
        return [json.loads(ln) for ln in lines if ln]

    def test_page_data_matches_backend(self):
        import re
        from proof.subject import DATA, FICHES, SALLES
        js = settings.BASE_DIR.parent / "frontend" / "prototype" / "js"
        html = "\n".join((js / f).read_text(encoding="utf-8") for f in ("config.js", "data.js"))
        row = lambda r: [r["id"], *(r["fields"][k] for k in ("titre", "date", "niveau", "periode", "sources"))]
        self.assertEqual(self.page_const(html, "SALLES"), SALLES)
        self.assertEqual(self.page_const(html, "BASE"), [row(r) for r in FICHES if r["id"].startswith("M-")])
        self.assertEqual(self.page_const(html, "OTHER"), [row(r) for r in FICHES if not r["id"].startswith("M-")])
        self.assertEqual(self.page_const(html, "PLANTED"), [row(r) for r in DATA["planted"]])
        complet = DATA["scenarios"]["complet"]
        self.assertEqual(self.page_const(html, "DEMO_PATCH"), complet["patch"])
        self.assertEqual([r[0] for r in self.page_const(html, "PLANTED")], complet["add"])
        seal = re.search(r"^const SEAL = (\d+);", html, re.M)
        self.assertEqual(int(seal.group(1)), SALLES[0]["nombre_fiches"])
