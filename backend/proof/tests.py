import json

from django.conf import settings
from django.test import TestCase

MOCKS = settings.BASE_DIR.parent / "contracts" / "mock"


def shape(x):
    """Keys only, recursively: what the frontend depends on."""
    if isinstance(x, dict):
        return {k: shape(v) for k, v in x.items()}
    if isinstance(x, list):
        return [shape(x[0])] if x else []
    return None


class ApiTests(TestCase):
    def post(self, url, data):
        return self.client.post(url, json.dumps(data), content_type="application/json")

    def start(self):
        res = self.post("/api/investigations/", {"result_key": "available_places"})
        self.assertEqual(res.status_code, 201)
        return res.json()

    def test_investigation_matches_mock_shape(self):
        inv = self.start()
        mock = json.loads((MOCKS / "investigation.json").read_text())
        self.assertEqual(shape(inv), shape(mock))
        self.assertEqual(inv["result"]["original_value"], 12)
        self.assertEqual(inv["result"]["proposed_value"], 13)
        self.assertEqual(inv["source"]["records_counted"], 13)
        self.assertEqual([r["id"] for r in inv["records"]], ["R-104", "R-109", "R-112"])
        self.assertEqual(self.client.get(f"/api/investigations/{inv['id']}/").json(), inv)

    def test_history_matches_mock_shape(self):
        inv = self.start()
        events = self.client.get(f"/api/investigations/{inv['id']}/history/").json()
        mock = json.loads((MOCKS / "history.json").read_text())
        self.assertEqual(shape(events), shape(mock))
        self.assertEqual([e["type"] for e in events],
                         ["investigation_started", "checks_completed", "finding_created"])

    def test_confirm_changes_number_and_logs(self):
        inv = self.start()
        fid = inv["findings"][0]["id"]
        res = self.post(f"/api/findings/{fid}/review/",
                        {"decision": "confirmed", "reason": "Same ref, same timestamp.", "reviewer": "Sidi"})
        self.assertEqual(res.status_code, 200)
        after = res.json()
        self.assertEqual(after["result"]["current_value"], 13)
        self.assertEqual(after["result"]["original_value"], 12)
        self.assertEqual(after["findings"][0]["review"]["status"], "confirmed")
        self.assertEqual(after["status"], "verified_by_checks")

        types = [e["type"] for e in self.client.get(f"/api/investigations/{inv['id']}/history/").json()]
        self.assertEqual(types[-2:], ["finding_reviewed", "result_recalculated"])

        [result] = self.client.get("/api/results/").json()
        self.assertEqual(result["value"], 13)
        self.assertEqual(result["verification"]["investigation_id"], inv["id"])

    def test_results_before_any_check(self):
        [result] = self.client.get("/api/results/").json()
        self.assertEqual((result["key"], result["value"], result["verification"]), ("available_places", 12, None))

    def test_errors(self):
        self.assertEqual(self.post("/api/investigations/", {"result_key": "nope"}).json()["error"]["code"],
                         "invalid_input")
        self.assertEqual(self.client.get("/api/investigations/INV-999/").status_code, 404)
        self.assertEqual(self.post("/api/findings/INV-999-F-001/review/", {}).status_code, 404)
        fid = self.start()["findings"][0]["id"]
        no_reason = self.post(f"/api/findings/{fid}/review/", {"decision": "confirmed", "reason": " "})
        self.assertEqual(no_reason.status_code, 400)
        bad_decision = self.post(f"/api/findings/{fid}/review/", {"decision": "pending", "reason": "x"})
        self.assertEqual(bad_decision.status_code, 400)
