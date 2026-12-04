"""Vera with a fake model and fake pages: no network, no quota spent."""
import io
import json
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings

from . import vera, views
from .tests import mock as load_mock, shape

PAGE = "https://en.wikipedia.org/wiki/Gene_therapy"
TEXT = ("In December 2017, the U.S. Food and Drug Administration approved Luxturna, a gene therapy for inherited "
        "retinal disease. In 2019, Zolgensma received approval for spinal muscular atrophy in young children. "
        "On 8 December 2023, the FDA approved Casgevy, the first therapy using CRISPR gene editing. "
        "Zolgensma trial results were published in 2018 in a major medical journal. "
        "Europe approved Glybera, the first gene therapy in the West, in 2012.")


class FakeSession(vera.Session):
    def chercher_wikipedia(self, requete, langue="fr"):
        self.keep(PAGE, TEXT)
        return [{"url": PAGE, "titre": "Gene therapy", "extrait": TEXT}]

    chercher_web = lire_page = lambda self, **kw: FakeSession.chercher_wikipedia(self, "")


def call(name, args, i=0):
    return {"id": f"c{i}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


def script(*turns):
    """A fake model that plays the given turns in order (each turn: a list of tool calls)."""
    seen = []

    def llm(messages):
        seen.append(messages)
        calls = turns[len(seen) - 1] if len(seen) <= len(turns) else []
        return {"role": "assistant", "content": "", "tool_calls": calls}
    llm.seen = seen
    return llm


def proof(year, quote, source_year=None, url=PAGE):
    return {"affirmation": "…", "citation": quote, "url": url, "date_fiche": str(year),
            "annee_source": str(source_year or year)}


SEARCH = [call("chercher_wikipedia", {"requete": "gene therapy approvals"})]
Q17 = "In December 2017, the U.S. Food and Drug Administration approved Luxturna"
Q19 = "In 2019, Zolgensma received approval for spinal muscular atrophy"
Q23 = "On 8 December 2023, the FDA approved Casgevy, the first therapy using CRISPR gene editing"


def reply(status, *proofs):
    return [call("repondre", {"statut": status, "reponse": "Réponse.", "preuves": list(proofs)}, 9)]


def ask(llm, fiche="M-07"):
    return vera.answer("Les dates sont-elles exactes ?", fiche, llm=llm, session=FakeSession())


class VeraChecksTests(SimpleTestCase):
    def test_every_date_backed_by_a_quote_is_corroborated(self):
        r = ask(script(SEARCH, reply("corrobore", proof(2017, Q17), proof(2019, Q19), proof(2023, Q23))))
        self.assertEqual(r["status"], "corroborated")
        self.assertEqual([d["status"] for d in r["dates"]], ["corroborated"] * 3)
        self.assertEqual(r["steps"][0]["tool"], "chercher_wikipedia")
        self.assertTrue(all(e["quote_found"] and e["source_quality"] == "reference" for e in r["evidence"]))

    def test_the_code_overrules_the_model_on_an_invented_quote(self):
        invented = "Zolgensma was approved in 2019 after a historic vote of the whole Senate."
        r = ask(script(SEARCH, reply("corrobore", proof(2017, Q17), proof(2019, invented), proof(2023, Q23))))
        self.assertEqual(r["model_status"], "corroborated")
        self.assertEqual(r["status"], "unsupported")
        self.assertEqual(r["dates"][1], {"year": 2019, "status": "unsupported", "evidence": None, "source_year": None, "strength": None})

    def test_a_date_with_no_proof_at_all_is_unsupported(self):
        r = ask(script(SEARCH, reply("corrobore", proof(2017, Q17), proof(2023, Q23))))
        self.assertEqual([d["status"] for d in r["dates"]], ["corroborated", "unsupported", "corroborated"])

    def test_year_gaps_are_compared_by_the_code(self):
        one_off = "Zolgensma trial results were published in 2018 in a major medical journal"
        r = ask(script(SEARCH, reply("corrobore", proof(2017, Q17), proof(2019, one_off, 2018), proof(2023, Q23))))
        self.assertEqual((r["dates"][1]["status"], r["status"]), ("to_qualify", "to_qualify"))
        far = "Europe approved Glybera, the first gene therapy in the West, in 2012"
        r = ask(script(SEARCH, reply("contredit", proof(2017, far, 2012), proof(2019, Q19), proof(2023, Q23))))
        self.assertEqual((r["dates"][0]["status"], r["status"]), ("contradicted", "contradicted"))

    def test_a_later_event_is_not_a_contradiction_unless_vera_says_so(self):
        far = "Europe approved Glybera, the first gene therapy in the West, in 2012"
        r = ask(script(SEARCH, reply("corrobore", proof(2017, far, 2012), proof(2019, Q19), proof(2023, Q23))))
        self.assertEqual(r["dates"][0], {"year": 2017, "status": "unsupported", "evidence": None, "source_year": None, "strength": None})

    def test_a_year_must_be_in_the_verified_words(self):
        quote = "the U.S. Food and Drug Administration approved Luxturna, a gene therapy"  # true, but no year
        r = ask(script(SEARCH, reply("corrobore", proof(2017, quote))))
        self.assertFalse(r["evidence"][0]["quote_found"])

    def test_a_quote_finished_by_the_model_is_trimmed_to_what_the_page_says(self):
        r = ask(script(SEARCH, reply("corrobore", proof(2023, Q23 + ", and it cured everyone overnight."))))
        e = r["evidence"][0]
        self.assertTrue(e["quote_found"] and e["quote_trimmed"])
        self.assertNotIn("overnight", e["quote"])

    def test_projections_are_not_checked_online(self):
        llm = script()
        r = ask(llm, "M-14")
        self.assertEqual((r["status"], r["model"], r["steps"]), ("not_checkable", None, []))
        self.assertEqual(llm.seen, [])

    def test_searches_are_capped_then_vera_must_answer(self):
        many = [SEARCH] * (vera.MAX_SEARCH_ROUNDS + 1)
        r = ask(script(*many, reply("corrobore", proof(2017, Q17))))
        self.assertEqual(len(r["steps"]), vera.MAX_SEARCH_ROUNDS + 1)
        self.assertEqual(r["steps"][-1]["results"], 0)  # the extra search was refused

    def test_no_answer_means_unavailable(self):
        with self.assertRaises(vera.VeraUnavailable):
            ask(script(SEARCH))

    def test_a_free_question_needs_a_verified_quote(self):
        llm = script(SEARCH, reply("corrobore", proof(2017, "Something no page says, written by the model itself.")))
        r = vera.answer("Luxturna date ?", llm=llm, session=FakeSession())
        self.assertEqual((r["fiche_id"], r["status"]), (None, "unsupported"))

    def test_source_quality(self):
        self.assertEqual(vera.source_quality("https://www.fda.gov/news"), "reference")
        self.assertEqual(vera.source_quality("https://pmc.ncbi.nlm.nih.gov/x"), "reference")
        self.assertEqual(vera.source_quality("https://www.lemonde.fr/x"), "press")
        self.assertEqual(vera.source_quality("https://www.chemdiv.com/x"), "other")

    def test_read_page_refuses_local_addresses(self):
        for url in ("http://localhost:8000/admin", "http://127.0.0.1/", "file:///etc/passwd", "http://10.0.0.1/"):
            self.assertEqual(vera.Session().lire_page(url), {"erreur": "Adresse refusée."})


class VeraApiTests(TestCase):
    def setUp(self):
        cache.clear()  # the rate limit counts in the cache
        patcher = mock.patch.object(vera, "saved_checks", dict)  # not the real saved file
        patcher.start(); self.addCleanup(patcher.stop)

    def post(self, data):
        return self.client.post("/api/vera/ask/", json.dumps(data), content_type="application/json")

    def test_ask_matches_mock(self):
        llm = script(SEARCH, reply("corrobore", proof(2017, Q17), proof(2019, Q19), proof(2023, Q23)))
        with mock.patch.object(vera, "call_llm", llm), mock.patch.object(vera, "Session", FakeSession):
            res = self.post({"question": "Les dates sont-elles exactes ?", "fiche_id": "M-07"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(shape(res.json()), shape(load_mock("vera_ask.json")))

    def test_errors(self):
        self.assertEqual(self.post({"question": " "}).status_code, 400)
        self.assertEqual(self.post({"question": "x" * 501}).status_code, 400)
        self.assertEqual(self.post({"question": "?", "fiche_id": "M-99"}).status_code, 404)
        with mock.patch.object(vera, "call_llm", side_effect=vera.VeraUnavailable("quota")):
            res = self.post({"question": "Luxturna ?", "fiche_id": "M-07"})
        self.assertEqual((res.status_code, res.json()["error"]["code"]), (503, "vera_unavailable"))


class VeraStreamTests(TestCase):
    def setUp(self):
        cache.clear()
        patcher = mock.patch.object(vera, "saved_checks", dict)  # not the real saved file
        patcher.start(); self.addCleanup(patcher.stop)

    def stream(self, data):
        res = self.client.post("/api/vera/ask/", json.dumps(data), content_type="application/json",
                               HTTP_ACCEPT="application/x-ndjson")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res["Content-Type"].startswith("application/x-ndjson"))
        return [json.loads(line) for line in b"".join(res.streaming_content).decode().splitlines()]

    def test_events_come_in_order_then_the_answer(self):
        llm = script(SEARCH, reply("corrobore", proof(2017, Q17), proof(2019, Q19), proof(2023, Q23)))
        with mock.patch.object(vera, "call_llm", llm), mock.patch.object(vera, "Session", FakeSession):
            events = self.stream({"question": "Dates ?", "fiche_id": "M-07"})
        self.assertEqual([e["type"] for e in events], ["start", "thinking", "search", "step", "thinking", "answer"])
        self.assertEqual(events[2], {"type": "search", "tool": "chercher_wikipedia", "input": "gene therapy approvals"})
        self.assertEqual(events[-1]["answer"]["status"], "corroborated")

    def test_the_same_question_is_answered_from_the_cache(self):
        llm = script(SEARCH, reply("corrobore", proof(2017, Q17), proof(2019, Q19), proof(2023, Q23)))
        with mock.patch.object(vera, "call_llm", llm), mock.patch.object(vera, "Session", FakeSession):
            first = self.stream({"question": "Dates ?", "fiche_id": "M-07"})[-1]["answer"]
            again = self.stream({"question": "  dates ? ", "fiche_id": "M-07"})
        self.assertEqual(len(llm.seen), 2)  # the second ask didn't call the model
        self.assertEqual([e["type"] for e in again], ["answer"])
        self.assertEqual((first["cached"], again[0]["answer"]["cached"]), (False, True))

    def test_an_unreachable_model_ends_the_stream_with_an_error(self):
        with mock.patch.object(vera, "call_llm", side_effect=vera.VeraUnavailable("quota")):
            events = self.stream({"question": "Luxturna ?", "fiche_id": "M-07"})
        self.assertEqual(events[-1]["type"], "error")
        self.assertEqual(events[-1]["error"]["code"], "vera_unavailable")


GENE = "https://www.genetherapy-news.example/approvals"   # a commercial site ("other")
FDA = "https://www.fda.gov/news/casgevy"                 # a reference


class Pages(FakeSession):
    """Two more pages: a commercial one and the FDA, plus a page about something else."""
    def chercher_wikipedia(self, requete, langue="fr"):
        super().chercher_wikipedia(requete, langue)
        self.keep(GENE, "Luxturna approvals. Luxturna was first approved in December 2017 by the FDA.")
        self.keep(FDA, "Casgevy news. On 8 December 2023, the FDA approved Casgevy for sickle cell disease.")
        self.keep("https://www.nobelprize.org/2020", "The Nobel Prize in Chemistry 2020 was awarded to Emmanuelle Charpentier and Jennifer Doudna.")
        return []


class VeraQualityTests(SimpleTestCase):
    def ask(self, *proofs):
        return vera.answer("Dates ?", "M-07", llm=script(SEARCH, reply("corrobore", *proofs)), session=Pages())

    def test_a_true_sentence_about_something_else_proves_nothing(self):
        nobel = "The Nobel Prize in Chemistry 2020 was awarded to Emmanuelle Charpentier and Jennifer Doudna"
        r = self.ask(proof(2017, Q17), proof(2019, Q19), proof(2023, nobel, 2020, url="https://www.nobelprize.org/2020"))
        e = r["evidence"][2]
        self.assertTrue(e["quote_found"])
        self.assertFalse(e["on_topic"])
        self.assertEqual((r["dates"][2]["status"], r["status"]), ("unsupported", "unsupported"))

    def test_the_page_around_the_quote_can_name_the_achievement(self):
        quote = "was first approved in December 2017 by the FDA"   # names no therapy, the page does
        r = self.ask(proof(2017, quote, url=GENE))
        self.assertTrue(r["evidence"][0]["on_topic"])

    def test_one_commercial_source_is_weak_a_reference_is_strong(self):
        weak = "Luxturna was first approved in December 2017 by the FDA"
        r = self.ask(proof(2017, weak, url=GENE), proof(2019, Q19), proof(2023, "On 8 December 2023, the FDA approved Casgevy for sickle cell disease", url=FDA))
        self.assertEqual([d["strength"] for d in r["dates"]], ["weak", "strong", "strong"])
        self.assertEqual((r["status"], r["strength"]), ("corroborated", "weak"))
        r = self.ask(proof(2017, weak, url=GENE), proof(2017, Q17), proof(2019, Q19), proof(2023, Q23))
        self.assertEqual((r["dates"][0]["strength"], r["strength"]), ("strong", "strong"))

    def test_keywords_cross_languages(self):
        keys = vera.fiche_keywords({"fields": {"titre": "Vaccins à ARN messager", "sources": ["OMS"]}})
        self.assertIn("vaccin", keys)
        self.assertTrue(vera.on_topic("the first mRNA vaccine was approved in 2020", "", keys))
        self.assertFalse(vera.on_topic("the new year started in November 2020", "", keys))


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "budget"}})
class VeraBudgetTests(SimpleTestCase):
    def test_past_the_daily_budget_vera_stops(self):
        cache.clear()
        with mock.patch.object(vera, "DAILY_CALLS", 2), mock.patch.dict("os.environ", {"OPENROUTER_API_KEY": "k"}), \
                mock.patch.object(vera, "_get", return_value=json.dumps({"choices": [{"message": {"content": "x"}}]})):
            vera.call_llm([]); vera.call_llm([])
            with self.assertRaises(vera.VeraUnavailable):
                vera.call_llm([])


class VeraSavedTests(TestCase):
    def setUp(self):
        cache.clear()
        self.saved = {"M-07": {**json.loads((vera.SAVED.parent.parent.parent.parent / "contracts" / "mock" / "vera_ask.json").read_text()),
                               "question": vera.precheck_question("M-07")}}
        patcher = mock.patch.object(vera, "saved_checks", lambda: self.saved)
        patcher.start(); self.addCleanup(patcher.stop)

    def post(self, data, **headers):
        return self.client.post("/api/vera/ask/", json.dumps(data), content_type="application/json", **headers)

    def test_the_saved_question_is_instant(self):
        with mock.patch.object(vera, "call_llm", side_effect=AssertionError("no AI call")):
            a = self.post({"question": "La fiche M-07 est-elle exacte ?", "fiche_id": "M-07"}).json()
        self.assertEqual((a["cached"], a["fallback"]), (True, False))

    def test_when_the_ai_fails_the_saved_check_is_the_fallback(self):
        with mock.patch.object(vera, "call_llm", side_effect=vera.VeraUnavailable("quota")):
            a = self.post({"question": "Et Zolgensma ?", "fiche_id": "M-07"}).json()
            self.assertEqual((a["fallback"], a["fiche_id"]), (True, "M-07"))
            res = self.post({"question": "Et Zolgensma ?", "fiche_id": "M-03"})
        self.assertEqual(res.status_code, 503)  # nothing saved for M-03

    @mock.patch("proof.views.VisitorThrottle.THROTTLE_RATES", {"vera": "2/hour"})
    def test_the_limit_is_per_visit_not_per_wifi(self):
        q = {"question": "La fiche M-07 est-elle exacte ?", "fiche_id": "M-07"}
        a, b = "visit-aaaaaaaa", "visit-bbbbbbbb"
        codes = [self.post(q, HTTP_X_PROOF_VISITOR=a).status_code for _ in range(3)]
        self.assertEqual(codes, [200, 200, 429])
        self.assertEqual(self.post(q, HTTP_X_PROOF_VISITOR=b).status_code, 200)  # same IP, another visitor


class VeraChecksApiTests(TestCase):
    """GET /api/vera/checks/: what hovering a card shows. It must never call the AI."""
    def setUp(self):
        cache.clear()
        self.saved = {"M-07": {**load_mock("vera_ask.json"), "question": vera.precheck_question("M-07")}}
        patcher = mock.patch.object(vera, "saved_checks", lambda: self.saved)
        patcher.start(); self.addCleanup(patcher.stop)

    def test_saved_checks_without_any_ai_call(self):
        with mock.patch.object(vera, "call_llm", side_effect=AssertionError("no AI call")):
            body = self.client.get("/api/vera/checks/").json()
        self.assertEqual(shape(body), shape(load_mock("vera_checks.json")))
        self.assertEqual((list(body["checks"]), body["checks"]["M-07"]["cached"]), (["M-07"], True))

    def test_a_check_asked_live_is_shared_and_filtered_by_id(self):
        live = {**load_mock("vera_ask.json"), "fiche_id": "M-03", "question": vera.precheck_question("M-03")}
        cache.set(views._vera_key("M-03", vera.precheck_question("M-03")), live, 60)
        cache.set(views._vera_key("M-05", "Autre question ?"), live, 60)  # another question: not a fiche check
        body = self.client.get("/api/vera/checks/?ids=M-03,M-05,nope").json()
        self.assertEqual(list(body["checks"]), ["M-03"])


class VeraReplayTests(TestCase):
    """Vera checks the fiche the visitor sees: the replay's damage applied, so she never contradicts the table."""
    def setUp(self):
        cache.clear()
        base = load_mock("vera_ask.json")
        self.saved = {i: {**base, "fiche_id": i, "question": vera.precheck_question(i)} for i in ("M-03", "M-14")}
        patcher = mock.patch.object(vera, "saved_checks", lambda: self.saved)
        patcher.start(); self.addCleanup(patcher.stop)

    def ask(self, fiche_id, scenario=None):
        data = {"question": vera.precheck_question(fiche_id), "fiche_id": fiche_id}
        if scenario:
            data["scenario"] = scenario
        return self.client.post("/api/vera/ask/", json.dumps(data), content_type="application/json")

    def test_the_replay_is_what_vera_sees(self):
        self.assertEqual(vera.fiche_by_id("M-03", "complet")["fields"]["sources"], [])
        self.assertEqual(vera.fiche_by_id("M-14", "complet")["fields"]["niveau"], "Technologie existante")
        self.assertTrue(vera.fiche_by_id("M-03")["fields"]["sources"])  # the real fiche is untouched

    def test_only_title_date_and_level_change_a_check(self):
        self.assertFalse(vera.replay_changes_check("M-03", "complet"))  # sources removed: same check
        self.assertTrue(vera.replay_changes_check("M-14", "complet"))   # level changed: another check
        self.assertFalse(vera.replay_changes_check("M-14", "propre"))

    def test_a_future_labelled_as_existing_is_not_checkable_without_the_ai(self):
        with mock.patch.object(vera, "call_llm", side_effect=AssertionError("no AI call")):
            a = self.ask("M-14", "complet").json()
        self.assertEqual((a["status"], a["cached"]), ("not_checkable", False))  # not the saved check of the real M-14
        self.assertIn("Technologie existante", a["answer"])
        self.assertNotIn("Scénario", a["answer"])  # never reveals the real level: that is the visitor's clue

    def test_an_empty_draft_has_nothing_to_check(self):
        self.saved["M-19"] = {**load_mock("vera_ask.json"), "fiche_id": "M-19", "status": "not_found",
                              "question": vera.precheck_question("M-19")}  # an AI answer saved for it must not win
        with mock.patch.object(vera, "call_llm", side_effect=AssertionError("no AI call")):
            a = self.ask("M-19", "complet").json()
        self.assertEqual(a["status"], "not_checkable")
        self.assertIn("pas de date", a["answer"])

    def test_checks_list_follows_the_replay(self):
        real = self.client.get("/api/vera/checks/?ids=M-03,M-14").json()["checks"]
        replay = self.client.get("/api/vera/checks/?ids=M-03,M-14&scenario=complet").json()["checks"]
        # M-03 keeps its check (only its sources changed); M-14 is answered by the code in both, never by a saved AI answer
        self.assertEqual((sorted(real), sorted(replay)), (["M-03"], ["M-03"]))

    def test_unknown_scenario_is_refused(self):
        self.assertEqual(self.ask("M-07", "nope").status_code, 400)
        self.assertEqual(self.client.get("/api/vera/checks/?scenario=nope").status_code, 400)


class PrecheckCommandTests(SimpleTestCase):
    def test_saves_each_answer_and_resumes(self):
        written, asked = {}, []
        canned = ask(script(SEARCH, reply("corrobore", proof(2017, Q17), proof(2019, Q19), proof(2023, Q23))))

        def fake_answer(question, fiche_id):
            asked.append(fiche_id)
            return {**canned, "question": question, "fiche_id": fiche_id}
        out = io.StringIO()
        with mock.patch.object(vera, "saved_checks", lambda: dict(written)), mock.patch.object(vera, "answer", fake_answer), \
                mock.patch("proof.management.commands.vera_precheck.save", side_effect=written.update):
            call_command("vera_precheck", "M-07", "M-03", "--limit", "1", stdout=out)
            self.assertEqual(list(written), ["M-07"])
            call_command("vera_precheck", "M-07", "M-03", stdout=out)
        self.assertEqual(asked, ["M-07", "M-03"])  # M-07 was not asked twice
        self.assertEqual(written["M-03"]["question"], "La fiche M-03 est-elle exacte ?")
