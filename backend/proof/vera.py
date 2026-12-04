"""Vera, the museum's AI archivist: she searches by herself, then the code checks what she says.

The model (any OpenAI-compatible API, OpenRouter by default) chooses its own searches with three tools
(Wikipedia, the web via Tavily, reading a page) and proposes an answer with evidence. It never has the
last word. The code then:
  - keeps a claim only if its quote is really on a page Vera read (otherwise: unsupported);
  - compares each fiche date with the year the source gives (same year / one year off / more);
  - rates each source's domain (reference / press / other);
  - computes the overall status itself; an AI answer never changes the count.

Projections and scenarios (2026–2046) are answered without calling the model: nothing online can
confirm the future. How Vera talks lives in vera_instructions.md, which anyone can edit.
"""
import ipaddress
import json
import logging
import os
import re
import socket
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import unescape
from pathlib import Path

from .subject import FICHES, FUTURE_LEVELS, PLANTED, RESULT_KEY, SCENARIOS, get_records

INSTRUCTIONS = Path(__file__).with_name("vera_instructions.md")
LLM_URL = os.environ.get("VERA_LLM_URL", "https://openrouter.ai/api/v1/chat/completions")
MODEL = os.environ.get("VERA_MODEL", "nvidia/nemotron-3.5-super-vl:free")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
MAX_SEARCH_ROUNDS = 3   # model turns that may search; parallel searches in one turn count once
MAX_MODEL_CALLS = 6
UA = "PROOF-museum-checker/0.1"
DAILY_CALLS = int(os.environ.get("VERA_DAILY_CALLS", "45"))  # model calls per day per provider, everyone together (free tier ≈ 50)
TAVILY_MONTHLY_CALLS = int(os.environ.get("TAVILY_MONTHLY_CALLS", "900"))  # web searches per month (free plan ≈ 1,000)

# Model statuses (French, as in the instructions) -> API statuses.
STATUS = {"corrobore": "corroborated", "a_nuancer": "to_qualify", "contredit": "contradicted",
          "introuvable": "not_found", "non_verifiable": "not_checkable"}
# Worst first: the overall status of a fiche is its worst date.
SEVERITY = ["contradicted", "unsupported", "to_qualify", "corroborated"]

REFERENCE = ("wikipedia.org", "wikidata.org", "nobelprize.org", "who.int", "fda.gov", "nih.gov", "nasa.gov",
             "esa.int", "cern.ch", "europa.eu", "un.org", "unesco.org", "ema.europa.eu", "inserm.fr", "cnrs.fr",
             "pasteur.fr", "nature.com", "science.org", "sciencedirect.com", "thelancet.com", "nejm.org",
             "cell.com", "pnas.org", "arxiv.org", "ieee.org", "britannica.com", "larousse.fr")
REFERENCE_SUFFIX = (".gov", ".gouv.fr", ".edu", ".int", ".ac.uk")
PRESS = ("lemonde.fr", "lefigaro.fr", "liberation.fr", "francetvinfo.fr", "france24.com", "rfi.fr",
         "radiofrance.fr", "bbc.com", "bbc.co.uk", "reuters.com", "apnews.com", "afp.com", "nytimes.com",
         "theguardian.com", "washingtonpost.com", "time.com", "cnn.com", "nationalgeographic.com",
         "scientificamerican.com", "newscientist.com", "sciencesetavenir.fr", "futura-sciences.com")


class VeraUnavailable(Exception):
    """The model or the search can't be reached (no key, quota, network). The page falls back to saved results."""


class ProviderUnavailable(VeraUnavailable):
    def __init__(self, provider, category, retryable):
        super().__init__(f"{provider} unavailable: {category}")
        self.provider = provider
        self.category = category
        self.retryable = retryable


log = logging.getLogger(__name__)
LLM_DEADLINE = threading.local()


# --- helpers --------------------------------------------------------------------------------------

def fiche_by_id(fid, scenario=None):
    """The fiche as the page shows it: with `scenario` (a Salle 1 replay such as `complet`), its damage applied,
    so Vera checks what the visitor sees (M-03 without its sources, M-14 labelled "Technologie existante")."""
    real = next((f for f in FICHES if f["id"] == fid), None) or PLANTED.get(fid)
    if not real or not scenario:
        return real
    try:
        records, _ = get_records(RESULT_KEY, scenario)
    except KeyError:
        return real
    return next((r for r in records if r["id"] == fid), real)


# What a check depends on. The fiche's own sources are not evidence (Vera's quotes come from pages she read),
# so a replay that only removes sources (M-03) keeps the same check.
CHECKED_FIELDS = ("titre", "date", "niveau")


def replay_changes_check(fid, scenario):
    """True when the replay changes what Vera would check on this fiche."""
    real, shown = fiche_by_id(fid), fiche_by_id(fid, scenario)
    return bool(real and shown) and any(real["fields"].get(k) != shown["fields"].get(k) for k in CHECKED_FIELDS)


def valid_scenario(name):
    return name is None or name in SCENARIOS


def code_says(fid, scenario=None):
    """True when the code answers this fiche by itself (see code_verdict): no saved or cached AI answer applies."""
    fiche = fiche_by_id(fid, scenario) if fid else None
    return bool(fiche and code_verdict(fiche))


def code_verdict(fiche):
    """What the code answers without asking the AI: a fiche with no date has nothing to confront with sources,
    and no source can confirm the future, whatever certainty level the fiche claims."""
    f, fid, ys = fiche["fields"], fiche["id"], fiche_years(fiche)
    if not ys:
        return (f"Rien à vérifier : {fid} n'a pas de date. "
                "Une affirmation sans date ne peut pas être confrontée aux sources.")
    if f.get("niveau") in FUTURE_LEVELS:
        return (f"Non vérifiable : {fid} est une projection ({f['niveau']}). "
                "Aucune source ne peut encore confirmer l'avenir ; je peux vérifier où en est la recherche aujourd'hui.")
    if min(ys) > datetime.now(timezone.utc).year:
        return (f"Non vérifiable : {fid} se présente comme « {f.get('niveau') or 'sans niveau'} », mais ses dates "
                f"({f.get('date')}) sont dans l'avenir. Aucune source ne peut confirmer aujourd'hui ce qui n'existe pas encore.")
    return None


def contains_personal_contact(text):
    email = re.search(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", text)
    phone = re.search(r"(?<!\w)(?:\+\d{1,3}[\s().-]?|0)[1-9](?:[\s().-]?\d){7,12}(?!\w)", text)
    north_american_phone = re.search(r"(?<!\w)\d{3}[-. ]\d{3}[-. ]\d{4}(?!\w)", text)
    return bool(email or phone or north_american_phone)


def fiche_years(fiche):
    """Explicit years only: '2017 · 2019 · 2023' -> [2017, 2019, 2023]. ('Années 2010' gives 2010, not a range.)"""
    return sorted({int(y) for y in re.findall(r"(?<!\d)(\d{4})(?!\d)", fiche["fields"].get("date") or "")})


def domain(url):
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def source_quality(url):
    d = domain(url)
    if any(d == s or d.endswith("." + s) for s in REFERENCE) or d.endswith(REFERENCE_SUFFIX):
        return "reference"
    if any(d == s or d.endswith("." + s) for s in PRESS):
        return "press"
    return "other"


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").lower()
    for a, b in (("’", "'"), ("‘", "'"), ("«", '"'), ("»", '"'), ("“", '"'), ("”", '"'), (" ", " ")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip(" .")


MIN_QUOTE = 40  # characters: shorter than this proves nothing


def verified_quote(quote, text):
    """The part of the quote that is really on the page, word for word (spacing and quote marks aside), or ''.

    A quote cut with '…' must have every piece on the page. Otherwise we keep the longest opening that
    is on the page: search results are often truncated, and the model sometimes finishes a sentence it
    never saw. The visitor is only shown what the source really says.
    """
    page = norm(text)
    pieces = [p.strip() for p in re.split(r"\.\.\.|…|\[\.\.\.\]", quote or "") if p.strip()]
    if len(pieces) > 1:
        ok = all(norm(p) in page for p in pieces) and sum(len(p) for p in pieces) >= MIN_QUOTE
        return " … ".join(pieces) if ok else ""
    words = (pieces[0] if pieces else "").split()
    lo, hi = 0, len(words)  # longest prefix on the page (if n words are, fewer are too)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if norm(" ".join(words[:mid])) in page:
            lo = mid
        else:
            hi = mid - 1
    found = " ".join(words[:lo])
    return found if len(found) >= MIN_QUOTE else ""


def quote_on_page(quote, text):
    return bool(verified_quote(quote, text))


def year_of(s):
    m = re.search(r"(?<!\d)(\d{4})(?!\d)", str(s or ""))
    return int(m.group(1)) if m else None


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


# --- tools (what Vera can do online) --------------------------------------------------------------

SEARCH_TTL = 6 * 3600   # seconds a search or page stays in memory: the same lookup twice costs nothing
_searches = {}          # (tool, args) -> (time, result, pages)
_searches_lock = threading.Lock()


def _get(url, data=None, headers=None, timeout=15, limit=2_000_000):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"User-Agent": UA, **({"Content-Type": "application/json"} if data is not None else {}),
                                          **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(limit).decode("utf-8", "ignore")


def _public_http_url(url):
    """Only plain web pages: no localhost, private network or other schemes (the URL comes from the model)."""
    p = urllib.parse.urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        addrs = {a[4][0] for a in socket.getaddrinfo(p.hostname, None)}
    except OSError:
        return False
    return all(ipaddress.ip_address(a.split("%")[0]).is_global for a in addrs)


def _cached(key, fetch):
    """fetch() -> (result, {url: text}). Kept for SEARCH_TTL; failures are not kept."""
    with _searches_lock:
        hit = _searches.get(key)
    if hit and time.time() - hit[0] < SEARCH_TTL:
        return hit[1], hit[2]
    result, pages = fetch()
    with _searches_lock:
        _searches[key] = (time.time(), result, pages)
    return result, pages


def _wikipedia(requete, langue):
    api = f"https://{langue}.wikipedia.org/w/api.php?"
    hits = json.loads(_get(api + urllib.parse.urlencode(
        {"action": "query", "list": "search", "srsearch": requete, "format": "json", "srlimit": 3})))["query"]["search"]

    def article(title):
        pages = json.loads(_get(api + urllib.parse.urlencode(
            {"action": "query", "prop": "extracts", "explaintext": 1, "titles": title,
             "format": "json", "redirects": 1})))["query"]["pages"]
        return next(iter(pages.values())).get("extract", "")

    titles = [h["title"] for h in hits]
    with ThreadPoolExecutor(max_workers=3) as pool:  # the three articles at once
        texts = list(pool.map(article, titles))
    urls = [f"https://{langue}.wikipedia.org/wiki/" + urllib.parse.quote(t.replace(" ", "_")) for t in titles]
    return ([{"url": u, "titre": t, "qualite": "reference", "extrait": x[:1500]} for u, t, x in zip(urls, titles, texts)],
            dict(zip(urls, texts)))


def _web(requete):
    _spend_search()
    try:
        d = json.loads(_get("https://api.tavily.com/search", {"query": requete, "max_results": 4, "search_depth": "basic"},
                            {"Authorization": "Bearer " + os.environ["TAVILY_API_KEY"]}))
    except Exception:
        _bump("vera:tavily:" + _today()[:7], 40 * 86400, -1)  # a failed search used no credit
        raise
    results = d.get("results", [])
    return ([{"url": r["url"], "titre": r.get("title", ""), "qualite": source_quality(r["url"]),
              "extrait": r.get("content", "")[:800]} for r in results],
            {r["url"]: r.get("content", "") for r in results})


def _read(url):
    raw = _get(url, timeout=12)
    raw = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw)
    text = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", raw))).strip()
    return {"url": url, "texte": text[:6000]}, {url: text}


class Session:
    """One question: the pages Vera actually read, the steps shown to the visitor, and a live feed of events."""

    def __init__(self, on_event=None):
        self.pages = {}   # url -> text read
        self.steps = []
        self.on_event = on_event
        self._lock = threading.Lock()

    def emit(self, event):
        if self.on_event:
            self.on_event(event)

    def keep(self, url, text):
        with self._lock:
            self.pages[url] = (self.pages.get(url, "") + "\n" + text).strip()

    def _use(self, key, fetch):
        result, pages = _cached(key, fetch)
        for url, text in pages.items():
            self.keep(url, text)
        return result

    def chercher_wikipedia(self, requete, langue="fr"):
        langue = langue if langue in ("fr", "en") else "fr"
        return self._use(("wiki", requete, langue), lambda: _wikipedia(requete, langue))

    def chercher_web(self, requete):
        if not os.environ.get("TAVILY_API_KEY"):
            return {"erreur": "Recherche web indisponible. Utilise Wikipédia."}
        try:
            return self._use(("web", requete), lambda: _web(requete))
        except VeraUnavailable:  # monthly search budget used up: Wikipedia is still free
            return {"erreur": "Recherche web indisponible. Utilise Wikipédia."}

    def lire_page(self, url):
        if not _public_http_url(url):
            return {"erreur": "Adresse refusée."}
        return self._use(("page", url), lambda: _read(url))


TOOLS = [
    {"type": "function", "function": {
        "name": "chercher_wikipedia", "description": "Cherche dans Wikipédia. Renvoie 3 articles avec un extrait.",
        "parameters": {"type": "object", "required": ["requete"], "properties": {
            "requete": {"type": "string"}, "langue": {"type": "string", "enum": ["fr", "en"]}}}}},
    {"type": "function", "function": {
        "name": "chercher_web", "description": "Cherche sur le web entier. Renvoie 4 pages avec un extrait.",
        "parameters": {"type": "object", "required": ["requete"], "properties": {"requete": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "lire_page", "description": "Lit le texte d'une page web (une source citée ou un résultat prometteur).",
        "parameters": {"type": "object", "required": ["url"], "properties": {"url": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "repondre", "description": "Ta réponse finale au visiteur. Une seule fois, à la fin.",
        "parameters": {"type": "object", "required": ["statut", "reponse", "preuves"], "properties": {
            "statut": {"type": "string", "enum": list(STATUS)},
            "reponse": {"type": "string", "description": "Deux phrases maximum."},
            "preuves": {"type": "array", "items": {
                "type": "object", "required": ["affirmation", "citation", "url"], "properties": {
                    "affirmation": {"type": "string", "description": "Ce que la source établit, en une phrase."},
                    "citation": {"type": "string", "description": "Une phrase copiée mot pour mot de la page."},
                    "url": {"type": "string", "description": "La page d'où vient la citation."},
                    "date_fiche": {"type": "string", "description": "La date de la fiche que cette preuve vérifie, s'il y en a une."},
                    "annee_source": {"type": "string", "description": "L'année donnée par la source."}}}}}}}},
]
SEARCH_TOOLS = {"chercher_wikipedia", "chercher_web", "lire_page"}


def _today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


_BUMP_LOCK = threading.Lock()


def _bump(key, ttl, by=1):
    """Add `by` to a usage counter and keep it for `ttl` seconds. Not cache.incr(): on the file cache it re-saves the
    value with the default 5-minute timeout, so every daily and monthly budget reset 5 minutes after the last call
    (found 4 Dec: Gemini 45/45 back to 0, the month's searches back to 0)."""
    from django.core.cache import cache
    with _BUMP_LOCK:  # the searches of one turn run in parallel threads
        value = max(int(cache.get(key) or 0) + by, 0)
        cache.set(key, value, ttl)
        return value


def _spend_call(provider="openrouter"):
    """One more model call today for this provider (Gemini and OpenRouter have separate free quotas).
    Past one provider's budget the router switches to the other; past both, Vera stops and the page uses saved checks."""
    key = f"vera:calls:{provider}:{_today()}"
    if _bump(key, 2 * 86400) > DAILY_CALLS:
        _bump(key, 2 * 86400, -1)  # a refused call is not a call
        # A provider error, so ProviderRouter moves on to the other provider (a plain VeraUnavailable stopped Vera
        # for the day as soon as Gemini's budget was spent, with OpenRouter's untouched).
        raise ProviderUnavailable(provider, "budget_spent", True)


def _refund_call(provider):
    """The call failed before any answer (denied, rate limited, down): it used none of the quota."""
    _bump(f"vera:calls:{provider}:{_today()}", 2 * 86400, -1)


# A provider that just refused us is left alone for a while: no wasted round trip (and no wasted
# seconds) on every question while a key is denied or a quota is empty.
COOLDOWN = {"access_denied": 3600, "rate_limited": 300, "provider_unavailable": 120, "network_error": 60,
            "budget_spent": 3600}


def _cooling(provider):
    from django.core.cache import cache
    return cache.get(f"vera:cool:{provider}")


def _start_cooldown(provider, category):
    from django.core.cache import cache
    if category in COOLDOWN:
        cache.set(f"vera:cool:{provider}", category, COOLDOWN[category])


def _spend_search():
    """Tavily's free plan is ~1,000 searches a month. Cached searches never get here."""
    key = "vera:tavily:" + _today()[:7]
    if _bump(key, 40 * 86400) > TAVILY_MONTHLY_CALLS:
        _bump(key, 40 * 86400, -1)
        raise VeraUnavailable("The web search budget for this month is used up.")


def usage_report():
    """What was spent so far: model calls today per provider, web searches this month, providers cooling down."""
    from django.core.cache import cache
    day, month = _today(), _today()[:7]
    return {
        "day": day,
        "models": {p: {"calls_today": cache.get(f"vera:calls:{p}:{day}", 0), "daily_limit": DAILY_CALLS,
                       "configured": bool(os.environ.get(k)), "cooling_down": _cooling(p)}
                   for p, k in (("gemini", "GEMINI_API_KEY"), ("openrouter", "OPENROUTER_API_KEY"))},
        "tavily": {"searches_this_month": cache.get(f"vera:tavily:{month}", 0), "monthly_limit": TAVILY_MONTHLY_CALLS,
                   "configured": bool(os.environ.get("TAVILY_API_KEY"))},
    }


def _request_timeout(maximum=60):
    deadline = getattr(LLM_DEADLINE, "value", None)
    if deadline is None:
        return maximum
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ProviderUnavailable("AI", "timeout", True)
    return min(maximum, remaining)


def _provider_error(provider, status):
    if status in (401, 403):
        category, retryable = "access_denied", True
    elif status == 429:
        category, retryable = "rate_limited", True
    elif status >= 500:
        category, retryable = "provider_unavailable", True
    else:
        category, retryable = "invalid_request", False
    log.warning("Vera provider failure provider=%s category=%s status=%s", provider, category, status)
    return ProviderUnavailable(provider, category, retryable)


def _openai_messages(messages):
    return [{key: value for key, value in message.items() if key != "_gemini_parts"}
            for message in messages]


def _with_signature(part):
    """Gemini 3 rejects a replayed function call without a thought signature (HTTP 400). Some models do not
    return one; Google documents this placeholder for that case."""
    if part.get("functionCall") and not part.get("thoughtSignature"):
        return {**part, "thoughtSignature": "skip_thought_signature_validator"}
    return part


def _gemini_contents(messages):
    contents, system, tool_names = [], [], {}
    for message in messages:
        role = message.get("role")
        content = message.get("content")
        if role == "system":
            if content:
                system.append(str(content))
            continue
        if role == "assistant":
            if message.get("_gemini_parts"):
                parts = [_with_signature(p) for p in message["_gemini_parts"]]
            else:
                parts = [{"text": str(content)}] if content else []
                for call in message.get("tool_calls", []):
                    fn = call["function"]
                    try:
                        args = json.loads(fn.get("arguments") or "{}")
                    except json.JSONDecodeError:
                        raise ProviderUnavailable("gemini", "invalid_request", False)
                    if not isinstance(args, dict):
                        raise ProviderUnavailable("gemini", "invalid_request", False)
                    parts.append(_with_signature({"functionCall": {"name": fn["name"], "args": args}}))
                    tool_names[call.get("id")] = fn["name"]
            if parts:
                contents.append({"role": "model", "parts": parts})
        elif role == "tool":
            name = message.get("name") or tool_names.get(message.get("tool_call_id"))
            if not name:
                raise ProviderUnavailable("gemini", "invalid_request", False)
            try:
                result = json.loads(content) if isinstance(content, str) else content
            except json.JSONDecodeError:
                result = {"result": content}
            contents.append({"role": "user", "parts": [
                {"functionResponse": {"name": name, "response": result if isinstance(result, dict)
                                      else {"result": result}}}
            ]})
        elif content:
            contents.append({"role": "user", "parts": [{"text": str(content)}]})
    return contents, system


def _gemini_tools():
    declarations = []
    for tool in TOOLS:
        fn = tool.get("function", tool)
        if fn.get("name"):
            declarations.append({key: fn[key] for key in ("name", "description", "parameters") if key in fn})
    return [{"functionDeclarations": declarations}] if declarations else []


def call_gemini_llm(messages):
    """Call Gemini's native API and normalize its response to Vera's tool loop."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise ProviderUnavailable("gemini", "not_configured", True)
    _spend_call("gemini")
    contents, system = _gemini_contents(messages)
    body = {
        "contents": contents,
        "tools": _gemini_tools(),
        "toolConfig": {"functionCallingConfig": {"mode": "AUTO"}},
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1500},
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": "\n".join(system)}]}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    try:
        raw = _get(url, body, {"x-goog-api-key": key}, timeout=_request_timeout())
        data = json.loads(raw)
    except urllib.error.HTTPError as e:
        _refund_call("gemini")
        raise _provider_error("gemini", e.code) from e
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        _refund_call("gemini")
        log.warning("Vera provider failure provider=gemini category=network_error")
        raise ProviderUnavailable("gemini", "network_error", True) from e
    candidates = data.get("candidates") or []
    if not candidates:
        _refund_call("gemini")
        raise ProviderUnavailable("gemini", "provider_unavailable", True)
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts if isinstance(part.get("text"), str))
    calls = []
    for index, part in enumerate(parts):
        fn = part.get("functionCall")
        if fn and fn.get("name"):
            calls.append({"id": fn.get("id") or f"gemini-call-{index}", "type": "function",
                          "function": {"name": fn["name"],
                                       "arguments": json.dumps(fn.get("args") or {}, ensure_ascii=False)}})
    return {"role": "assistant", "content": text or None, "tool_calls": calls, "_gemini_parts": parts}


def call_llm(messages):
    """One OpenRouter model turn. Returns the assistant message (OpenAI format)."""
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise ProviderUnavailable("openrouter", "not_configured", False)
    _spend_call("openrouter")
    body = {"model": MODEL, "messages": _openai_messages(messages), "tools": TOOLS, "tool_choice": "auto",
            "temperature": 0.2, "reasoning": {"enabled": False}, "max_tokens": 1500}
    try:
        d = json.loads(_get(LLM_URL, body, {"Authorization": "Bearer " + key},
                            timeout=_request_timeout()))
    except urllib.error.HTTPError as e:
        _refund_call("openrouter")
        raise _provider_error("openrouter", e.code) from e
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        _refund_call("openrouter")
        log.warning("Vera provider failure provider=openrouter category=network_error")
        raise ProviderUnavailable("openrouter", "network_error", True) from e
    if "error" in d or not d.get("choices"):
        _refund_call("openrouter")
        raise ProviderUnavailable("openrouter", "provider_unavailable", True)
    return d["choices"][0]["message"]


class ProviderRouter:
    """Use Gemini first and switch once to OpenRouter for this question."""

    def __init__(self, on_event=None):
        if os.environ.get("GEMINI_API_KEY") and not _cooling("gemini"):
            self.provider = "gemini"
            self.model = GEMINI_MODEL
        else:
            log.info("Vera skips gemini: %s", _cooling("gemini") or "not_configured")
            self.provider = "openrouter"
            self.model = MODEL
        self.switched = False
        self.on_event = on_event
        self.deadline = time.monotonic() + 40

    def __call__(self, messages):
        previous_deadline = getattr(LLM_DEADLINE, "value", None)
        LLM_DEADLINE.value = self.deadline
        try:
            if time.monotonic() >= self.deadline:
                raise VeraUnavailable("Vera request deadline exceeded.")
            if self.provider == "openrouter":
                try:
                    return call_llm(messages)
                except ProviderUnavailable as e:
                    log.warning("Vera providers exhausted provider=%s category=%s", e.provider, e.category)
                    raise VeraUnavailable("No AI provider is available.") from e
            try:
                return call_gemini_llm(messages)
            except ProviderUnavailable as e:
                if not e.retryable or self.switched:
                    raise VeraUnavailable("Gemini is unavailable.") from e
                _start_cooldown("gemini", e.category)
                self.provider = "openrouter"
                self.model = MODEL
                self.switched = True
                log.warning("Vera failover from=gemini to=openrouter category=%s", e.category)
                if self.on_event:
                    self.on_event({"type": "provider_fallback", "from_provider": "gemini",
                                   "to_provider": "openrouter", "reason": e.category})
                try:
                    return call_llm(messages)
                except ProviderUnavailable as backup_error:
                    log.warning("Vera providers exhausted provider=%s category=%s",
                                backup_error.provider, backup_error.category)
                    raise VeraUnavailable("No AI provider is available.") from backup_error
        finally:
            LLM_DEADLINE.value = previous_deadline


# --- the loop -------------------------------------------------------------------------------------

def _prompt(question, fiche):
    lines = []
    if fiche:
        f = fiche["fields"]
        lines.append(f"Fiche {fiche['id']} : « {f.get('titre')} » · date : {f.get('date') or '(aucune)'} · "
                     f"niveau : {f.get('niveau') or '(aucun)'} · salle : {f.get('salle')}")
        lines.append("Sources citées par la fiche : " + (" | ".join(f.get("sources") or []) or "aucune"))
        ys = fiche_years(fiche)
        if ys:
            lines.append("Dates à vérifier une par une (remplis date_fiche dans chaque preuve) : " + ", ".join(map(str, ys)))
    lines.append(f"Question du visiteur : {question}")
    return "\n".join(lines)


def _run_tool(session, name, args, allowed):
    """One tool call -> (result for the model, step for the visitor or None)."""
    if not isinstance(args, dict):
        return {"erreur": "Arguments JSON invalides."}, None
    if name not in SEARCH_TOOLS:
        return {"erreur": f"Outil inconnu : {name}."}, None
    # Some models accent the argument name ("requête"); accept it.
    args = {k.replace("ê", "e"): v for k, v in args.items()}
    shown = str(args.get("requete") or args.get("url") or "")
    t0 = time.monotonic()
    if not allowed:
        result = {"erreur": "Limite de recherches atteinte. Réponds maintenant avec l'outil repondre."}
    else:
        session.emit({"type": "search", "tool": name, "input": shown})
        try:
            result = getattr(session, name)(**args)
        except Exception as e:  # a failed search is information for the model, not a crash
            result = {"erreur": f"Échec : {type(e).__name__}"}
    found = len(result) if isinstance(result, list) else int("erreur" not in result)
    step = {"tool": name, "input": shown, "results": found, "ms": int((time.monotonic() - t0) * 1000)}
    session.emit({"type": "step", **step})
    return result, step


def run_agent(question, fiche, session, llm=None):
    """Let the model search and answer. Returns the arguments of its `repondre` call.
    The searches the model asks for in one turn run at the same time."""
    messages = [{"role": "system", "content": INSTRUCTIONS.read_text(encoding="utf-8")},
                {"role": "user", "content": _prompt(question, fiche)}]
    llm, rounds, nudged = llm or call_llm, 0, False
    for turn in range(MAX_MODEL_CALLS):
        session.emit({"type": "thinking", "turn": turn + 1})
        msg = llm(messages)
        calls = msg.get("tool_calls") or []
        messages.append({"role": "assistant", "content": msg.get("content") or "", **({"tool_calls": calls} if calls else {})})
        if not calls:
            if nudged:
                break
            nudged = True
            messages.append({"role": "user", "content": "Donne ta réponse finale avec l'outil repondre."})
            continue
        parsed = []
        for c in calls:
            try:
                args = json.loads(c["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = None
            if c["function"]["name"] == "repondre" and isinstance(args, dict):
                return args
            parsed.append((c, args))
        rounds += any(c["function"]["name"] in SEARCH_TOOLS for c, _ in parsed)
        allowed = rounds <= MAX_SEARCH_ROUNDS
        with ThreadPoolExecutor(max_workers=4) as pool:
            done = list(pool.map(lambda ca: _run_tool(session, ca[0]["function"]["name"], ca[1], allowed), parsed))
        for (c, _), (result, step) in zip(parsed, done):
            if step:
                session.steps.append(step)
            messages.append({"role": "tool", "tool_call_id": c.get("id", c["function"]["name"]),
                             "content": json.dumps(result, ensure_ascii=False)})
        if rounds >= MAX_SEARCH_ROUNDS and not nudged:
            nudged = True
            messages.append({"role": "user", "content": "Tu as assez cherché. Réponds maintenant avec l'outil repondre."})
    raise VeraUnavailable("Vera did not give an answer.")


# --- the checks (code, not the model) -------------------------------------------------------------

# Words that say nothing about which achievement a sentence is about.
GENERIC = set("""
janvier fevrier mars avril juin juillet aout septembre octobre novembre decembre
january february march april june july august september october november december
premier premiere premiers premieres first nouveau nouvelle nouveaux nouvelles annee annees years depuis
international internationale national nationale fondation declaration declarations sommet edition
humain humaine humains humaines monde world mondial global science sciences scientifique
""".split())


def _words(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", s)


def fiche_keywords(fiche):
    """What names the achievement: long words of the title and sources (cut to 6 letters, so 'vaccins' and
    'vaccine', 'thérapie' and 'therapy' meet), plus acronyms and short names (FDA, CRISPR, ARN)."""
    f = fiche["fields"]
    text = " ".join([f.get("titre") or "", *(f.get("sources") or [])])
    keys = {w[:6] for w in _words(text) if len(w) >= 6 and not w.isdigit() and w not in GENERIC}
    keys |= {a.lower() for a in re.findall(r"\b[A-Z][A-Z0-9]{2,}\b", text)}
    return keys


def on_topic(quote, page, keys):
    """The quote, or the page right around it, names the fiche's achievement. A true sentence about
    something else proves nothing ('The Nobel Prize 2020…' can't back any date that happens to be 2020)."""
    if not keys:
        return True
    at = norm(page).find(norm(quote)[:80])
    window = norm(page)[max(0, at - 400): at + len(quote) + 400] if at >= 0 else norm(quote)
    return any(w in keys or (len(w) >= 6 and w[:6] in keys) for w in _words(window) if len(w) >= 3)


def strong(evidence):
    """A reference or press source, or two independent sites. Otherwise: 'source faible'."""
    return (any(e["source_quality"] in ("reference", "press") for e in evidence)
            or len({e["domain"] for e in evidence}) >= 2)


def check_evidence(proposal, session, fiche=None):
    keys = fiche_keywords(fiche) if fiche else set()
    evidence = []
    for p in proposal.get("preuves") or []:
        if not isinstance(p, dict):
            continue
        url = str(p.get("url") or "")
        text = session.pages.get(url)
        if text is None:  # the model may cite a page it read under a slightly different URL
            url = next((u for u, t in session.pages.items() if quote_on_page(p.get("citation"), t)), url)
            text = session.pages.get(url, "")
        quote = str(p.get("citation") or "")
        kept = verified_quote(quote, text)
        source_year = year_of(p.get("annee_source"))
        # A date is proven only if the verified words contain it.
        found = bool(kept) and (source_year is None or str(source_year) in kept)
        evidence.append({
            "claim": str(p.get("affirmation") or ""),
            "quote": kept if found else quote,
            "quote_trimmed": found and kept != quote.strip(),
            "quote_found": found,
            "on_topic": found and on_topic(kept, text, keys),
            "url": url, "domain": domain(url), "source_quality": source_quality(url),
            "fiche_year": year_of(p.get("date_fiche")), "source_year": source_year,
        })
    return evidence


def usable(e):
    return e["quote_found"] and e["on_topic"]


def date_verdict(year, evidence, model_status=None):
    """One fiche date against the verified, on-topic evidence about it. A source year more than one year
    off is a contradiction only if Vera says so too: the Nobel 2020 for a 2012 discovery is a later event,
    not a contradiction, and a false "contredit" hurts trust most. Otherwise the date stays unsupported."""
    about = [e for e in evidence if usable(e) and e["source_year"]
             and (e["fiche_year"] == year or (e["fiche_year"] is None and abs(e["source_year"] - year) <= 1))]
    gaps = {abs(e["source_year"] - year) for e in about}
    if 0 in gaps:
        status = "corroborated"
    elif 1 in gaps:
        status = "to_qualify"
    elif gaps and model_status == "contradicted":
        status = "contradicted"
    else:
        status = "unsupported"
    best = min(about, key=lambda e: abs(e["source_year"] - year), default=None) if status != "unsupported" else None
    exact = [e for e in about if e["source_year"] == year]
    return {"year": year, "status": status, "evidence": evidence.index(best) if best else None,
            "source_year": best["source_year"] if best else None,
            "strength": ("strong" if strong(exact) else "weak") if status == "corroborated" else None}


def overall(model_status, evidence, dates):
    """(status, strength). A fiche is as weak as its weakest date, when Vera was checking dates
    (a question about the author isn't)."""
    if dates and any(e["fiche_year"] for e in evidence):
        status = min((d["status"] for d in dates), key=SEVERITY.index)
        weak = any(d["strength"] == "weak" for d in dates)
        return status, ("weak" if weak else "strong") if status == "corroborated" else None
    if model_status in ("not_found", "not_checkable"):
        return model_status, None
    good = [e for e in evidence if usable(e)]
    if not good:
        return "unsupported", None
    return model_status, ("strong" if strong(good) else "weak") if model_status == "corroborated" else None


# --- saved checks (made ahead of time by `manage.py vera_precheck`) --------------------------------

SAVED = Path(__file__).parent / "data" / "vera_checks.json"


def precheck_question(fiche_id):
    return f"La fiche {fiche_id} est-elle exacte ?"


def saved_checks():
    try:
        return json.loads(SAVED.read_text(encoding="utf-8")).get("checks", {})
    except FileNotFoundError:
        return {}


def saved_answer(fiche_id, question=None, scenario=None):
    """The saved check of a fiche; with `question`, only if it is the same question. Saved checks were made on the
    real fiches: none applies when the replay changes what would be checked."""
    if scenario and fiche_id and replay_changes_check(fiche_id, scenario):
        return None
    if code_says(fiche_id, scenario):  # the code's verdict wins over any AI answer saved for it
        return None
    a = saved_checks().get(fiche_id) if fiche_id else None
    if a and (question is None or norm(question) == norm(a["question"])):
        return a
    return None


def answer(question, fiche_id=None, llm=None, session=None, on_event=None, scenario=None):
    """The full answer the page shows. Raises VeraUnavailable when the AI or the search is out of reach.
    `scenario`: check the fiche as that replay shows it."""
    fiche = fiche_by_id(fiche_id, scenario) if fiche_id else None
    base = {"question": question, "fiche_id": fiche["id"] if fiche else None, "model": MODEL,
            "checked_at": now_iso(), "cached": False, "fallback": False, "model_status": None, "strength": None,
            "steps": [], "evidence": [], "dates": []}
    said = code_verdict(fiche) if fiche else None
    if said:
        return {**base, "model": None, "status": "not_checkable", "answer": said}
    session = session or Session(on_event)
    router = None
    if llm is None:
        router = ProviderRouter(on_event)
        llm = router
    try:
        proposal = run_agent(question, fiche, session, llm)
    finally:
        if router:
            LLM_DEADLINE.value = None
    evidence = check_evidence(proposal, session, fiche)
    model_status = STATUS.get(proposal.get("statut"), "not_found")
    dates = [date_verdict(y, evidence, model_status) for y in fiche_years(fiche)] if fiche else []
    status, strength = overall(model_status, evidence, dates)
    if router:
        base["model"] = router.model
    return {**base, "status": status, "strength": strength, "model_status": model_status,
            "answer": str(proposal.get("reponse") or "")[:600], "evidence": evidence, "dates": dates,
            "steps": session.steps}
