import json
import urllib.error
import os
from unittest import mock

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings

from . import vera
from . import views


class ProviderRouterTests(SimpleTestCase):
    def setUp(self):
        cache.clear()  # a cooldown from one test must not leak into the next

    def test_uses_gemini_first(self):
        response = {"role": "assistant", "content": "ok"}
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
                mock.patch.object(vera, "call_gemini_llm", return_value=response) as gemini, \
                mock.patch.object(vera, "call_llm") as openrouter:
            router = vera.ProviderRouter()
            self.assertEqual(router([]), response)
        gemini.assert_called_once_with([])
        openrouter.assert_not_called()
        self.assertEqual(router.model, vera.GEMINI_MODEL)

    def test_switches_once_and_stays_on_openrouter(self):
        response = {"role": "assistant", "content": "ok"}
        events = []
        failure = vera.ProviderUnavailable("gemini", "rate_limited", True)
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
                mock.patch.object(vera, "call_gemini_llm", side_effect=failure) as gemini, \
                mock.patch.object(vera, "call_llm", return_value=response) as openrouter:
            router = vera.ProviderRouter(events.append)
            self.assertEqual(router([]), response)
            self.assertEqual(router([]), response)
        gemini.assert_called_once()
        self.assertEqual(openrouter.call_count, 2)
        self.assertEqual(events, [{
            "type": "provider_fallback", "from_provider": "gemini",
            "to_provider": "openrouter", "reason": "rate_limited",
        }])
        self.assertEqual(router.model, vera.MODEL)

    def test_does_not_fallback_on_invalid_request(self):
        failure = vera.ProviderUnavailable("gemini", "invalid_request", False)
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
                mock.patch.object(vera, "call_gemini_llm", side_effect=failure), \
                mock.patch.object(vera, "call_llm") as openrouter:
            with self.assertRaises(vera.VeraUnavailable):
                vera.ProviderRouter()([])
        openrouter.assert_not_called()

    def test_both_providers_unavailable(self):
        primary = vera.ProviderUnavailable("gemini", "rate_limited", True)
        backup = vera.ProviderUnavailable("openrouter", "rate_limited", True)
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
                mock.patch.object(vera, "call_gemini_llm", side_effect=primary), \
                mock.patch.object(vera, "call_llm", side_effect=backup):
            with self.assertRaises(vera.VeraUnavailable):
                vera.ProviderRouter()([])


class GeminiAdapterTests(SimpleTestCase):
    @mock.patch.object(vera, "_spend_call")
    @mock.patch.object(vera, "_get")
    def test_normalizes_native_function_calls(self, get, spend):
        get.return_value = json.dumps({
            "candidates": [{"content": {"parts": [
                {"functionCall": {"name": "chercher_web", "args": {"query": "CRISPR"}}}
            ]}}]
        })
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            answer = vera.call_gemini_llm([{"role": "user", "content": "Check CRISPR"}])
        self.assertEqual(answer["role"], "assistant")
        self.assertEqual(answer["tool_calls"][0]["function"]["name"], "chercher_web")
        self.assertEqual(json.loads(answer["tool_calls"][0]["function"]["arguments"]), {"query": "CRISPR"})
        self.assertEqual(answer["_gemini_parts"][0]["functionCall"]["name"], "chercher_web")
        self.assertEqual(get.call_args.args[0], (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{vera.GEMINI_MODEL}:generateContent"
        ))
        self.assertEqual(get.call_args.args[2], {"x-goog-api-key": "test-key"})
        spend.assert_called_once()

    def test_converts_tool_responses_back_to_gemini_contents(self):
        contents, system = vera._gemini_contents([
            {"role": "system", "content": "Be precise"},
            {"role": "user", "content": "Check this"},
            {"role": "assistant", "_gemini_parts": [
                {"functionCall": {"name": "chercher_web", "args": {"query": "x"}}}
            ]},
            {"role": "tool", "name": "chercher_web", "content": "{\"results\": []}"},
        ])
        self.assertEqual(system, ["Be precise"])
        self.assertEqual(contents[-1]["parts"][0]["functionResponse"]["name"], "chercher_web")
        self.assertEqual(contents[-1]["parts"][0]["functionResponse"]["response"], {"results": []})


class VisitorPrivacyTests(SimpleTestCase):
    def test_detects_common_contact_details_without_matching_fiche_dates(self):
        self.assertTrue(vera.contains_personal_contact("Contact me at visitor@example.org"))
        self.assertTrue(vera.contains_personal_contact("Appelez le 06 12 34 56 78"))
        self.assertTrue(vera.contains_personal_contact("Call 212-555-0198"))
        self.assertFalse(vera.contains_personal_contact("La date de M-08 est-elle exacte ?"))


class VisitorPrivacyApiTests(TestCase):
    def test_contact_details_are_rejected_before_provider_calls(self):
        with mock.patch.object(vera, "call_gemini_llm", side_effect=AssertionError("provider called")), \
                mock.patch.object(vera, "call_llm", side_effect=AssertionError("provider called")):
            response = self.client.post(
                "/api/vera/ask/",
                json.dumps({"question": "Contact visitor@example.org", "fiche_id": "M-08"}),
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "invalid_input")


class ProviderFallbackStreamTests(TestCase):
    def test_fallback_event_is_streamed_before_the_answer(self):
        answer = {"status": "corroborated", "answer": "Les dates concordent.",
                  "dates": [], "evidence": [], "steps": []}

        def fake_answer(question, fiche_id=None, on_event=None, scenario=None):
            on_event({"type": "provider_fallback", "from_provider": "gemini",
                      "to_provider": "openrouter", "reason": "rate_limited"})
            return answer

        # no saved check: otherwise M-08 (pre-checked in vera_checks.json) answers instantly, without the AI
        with mock.patch.object(views.vera, "answer", side_effect=fake_answer), \
                mock.patch.object(views.vera, "saved_checks", return_value={}):
            response = self.client.post(
                "/api/vera/ask/",
                json.dumps({"question": "La fiche M-08 est-elle exacte ?", "fiche_id": "M-08"}),
                content_type="application/json",
                HTTP_ACCEPT="application/x-ndjson",
                HTTP_X_PROOF_VISITOR="provider-fallback-test",
            )
            events = [json.loads(line) for line in b"".join(response.streaming_content).decode().splitlines()]
        self.assertEqual([event["type"] for event in events], ["start", "provider_fallback", "answer"])


CACHE = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "usage"}}


class FileCacheBudgetTests(SimpleTestCase):
    """The server keeps its counters in the file cache, where cache.incr() shortened them to 5 minutes."""
    def test_a_counter_keeps_its_lifetime_on_the_file_cache(self):
        import pickle
        import tempfile
        import time
        with tempfile.TemporaryDirectory() as d, override_settings(CACHES={"default": {
                "BACKEND": "django.core.cache.backends.filebased.FileBasedCache", "LOCATION": d}}):
            from django.core.cache import caches
            caches["default"].clear()
            vera._bump("probe", 2 * 86400); vera._bump("probe", 2 * 86400)
            fc = caches["default"]
            with open(fc._key_to_file("probe"), "rb") as f:
                expires = pickle.load(f)
            self.assertEqual(fc.get("probe"), 2)
            self.assertGreater(expires - time.time(), 86400)  # days, not the default 300 s


@override_settings(CACHES=CACHE)
class UsageBudgetTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_each_provider_has_its_own_daily_budget(self):
        with mock.patch.object(vera, "DAILY_CALLS", 1):
            vera._spend_call("gemini")
            vera._spend_call("openrouter")
            with self.assertRaises(vera.VeraUnavailable):
                vera._spend_call("gemini")
        self.assertEqual(vera.usage_report()["models"]["gemini"]["calls_today"], 1)

    def test_a_spent_gemini_budget_switches_to_openrouter(self):
        """Gemini's daily cap used to stop Vera for the day, with OpenRouter's whole budget unused."""
        response = {"role": "assistant", "content": "ok"}
        with mock.patch.object(vera, "DAILY_CALLS", 1), mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), \
                mock.patch.object(vera, "_get", return_value=json.dumps({"candidates": []})), \
                mock.patch.object(vera, "call_llm", return_value=response) as openrouter:
            vera._spend_call("gemini")  # today's Gemini budget is now spent
            router = vera.ProviderRouter()
            self.assertEqual(router([]), response)
        openrouter.assert_called_once()
        self.assertEqual(router.provider, "openrouter")
        self.assertEqual(vera._cooling("gemini"), "budget_spent")  # the next questions skip Gemini

    def test_a_failed_call_costs_nothing(self):
        denied = urllib.error.HTTPError("u", 403, "denied", {}, None)
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), mock.patch.object(vera, "_get", side_effect=denied):
            with self.assertRaises(vera.ProviderUnavailable):
                vera.call_gemini_llm([{"role": "user", "content": "x"}])
        self.assertEqual(vera.usage_report()["models"]["gemini"]["calls_today"], 0)

    def test_a_denied_provider_is_skipped_for_the_next_questions(self):
        response = {"role": "assistant", "content": "ok"}
        denied = vera.ProviderUnavailable("gemini", "access_denied", True)
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), \
                mock.patch.object(vera, "call_gemini_llm", side_effect=denied) as gemini, \
                mock.patch.object(vera, "call_llm", return_value=response):
            vera.ProviderRouter()([])
            second = vera.ProviderRouter()
            second([])
        gemini.assert_called_once()  # the second question did not even try Gemini
        self.assertEqual(second.provider, "openrouter")

    def test_invalid_requests_do_not_start_a_cooldown(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), \
                mock.patch.object(vera, "call_gemini_llm", side_effect=vera.ProviderUnavailable("gemini", "invalid_request", False)):
            with self.assertRaises(vera.VeraUnavailable):
                vera.ProviderRouter()([])
        self.assertIsNone(vera._cooling("gemini"))

    def test_web_search_stops_at_the_monthly_cap_and_cached_ones_are_free(self):
        page = json.dumps({"results": [{"url": "https://example.org/a", "title": "A", "content": "x"}]})
        vera._searches.clear()
        with mock.patch.object(vera, "TAVILY_MONTHLY_CALLS", 1), mock.patch.dict(os.environ, {"TAVILY_API_KEY": "k"}), \
                mock.patch.object(vera, "_get", return_value=page) as get:
            session = vera.Session()
            self.assertIn("url", session.chercher_web("un")[0])
            session.chercher_web("un")  # cache hit: no call, no credit
            self.assertEqual(get.call_count, 1)
            self.assertIn("erreur", session.chercher_web("deux"))  # cap reached: told to use Wikipedia
            self.assertEqual(get.call_count, 1)
        self.assertEqual(vera.usage_report()["tavily"]["searches_this_month"], 1)


class GeminiThoughtSignatureTests(SimpleTestCase):
    def test_replayed_function_calls_always_carry_a_thought_signature(self):
        from proof.vera import _gemini_contents
        messages = [
            {"role": "user", "content": "q"},
            {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "chercher_web", "arguments": "{\"requete\": \"x\"}"}}]},
            {"role": "tool", "tool_call_id": "c1", "name": "chercher_web", "content": "[]"},
        ]
        contents, _ = _gemini_contents(messages)
        call = contents[1]["parts"][0]
        self.assertTrue(call["thoughtSignature"])
        replay = [{"role": "assistant", "content": None, "tool_calls": [], "_gemini_parts": [{"functionCall": {"name": "a", "args": {}}}]}]
        self.assertTrue(_gemini_contents(replay)[0][0]["parts"][0]["thoughtSignature"])
