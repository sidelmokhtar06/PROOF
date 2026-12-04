import json
import os
from unittest import mock

from django.test import SimpleTestCase, TestCase

from . import vera
from . import views


class ProviderRouterTests(SimpleTestCase):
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

        def fake_answer(question, fiche_id=None, on_event=None):
            on_event({"type": "provider_fallback", "from_provider": "gemini",
                      "to_provider": "openrouter", "reason": "rate_limited"})
            return answer

        with mock.patch.object(views.vera, "answer", side_effect=fake_answer):
            response = self.client.post(
                "/api/vera/ask/",
                json.dumps({"question": "La fiche M-08 est-elle exacte ?", "fiche_id": "M-08"}),
                content_type="application/json",
                HTTP_ACCEPT="application/x-ndjson",
                HTTP_X_PROOF_VISITOR="provider-fallback-test",
            )
            events = [json.loads(line) for line in b"".join(response.streaming_content).decode().splitlines()]
        self.assertEqual([event["type"] for event in events], ["start", "provider_fallback", "answer"])
