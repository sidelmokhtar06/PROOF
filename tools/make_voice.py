#!/usr/bin/env python3
"""Generate Vera's voice lines as mp3 files with ElevenLabs.

Reads the VERA = { key:"text", ... } block from the PROOF page's js/vera.js and writes
<out_dir>/<key>.mp3 for every line. The API key is read from .env
(ELEVENLABS_API_KEY=sk_...) and never ends up in the page.

Usage:
    python3 tools/make_voice.py frontend/prototype/js/vera.js frontend/prototype/voix/ [--voice VOICE_ID] [--force]
    python3 tools/make_voice.py PAGE OUT --dry-run   # which lines would be made, and their character cost
    python3 tools/make_voice.py --quota              # characters left this month

Characters are the free plan's currency (10,000 a month). Before spending any, the script compares the cost
with what is left and stops if it would not fit, so a --force never half-regenerates the voice.
"""
import argparse, json, pathlib, re, sys, urllib.request, urllib.error

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_VOICE = "Xb7hH8MSUJpSbSDYk0k2"  # Alice (ElevenLabs premade)
MODEL = "eleven_multilingual_v2"


def api_key():
    env = ROOT / ".env"
    for line in env.read_text(encoding="utf-8").splitlines() if env.exists() else []:
        if line.startswith("ELEVENLABS_API_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("ELEVENLABS_API_KEY missing from .env")


def quota(key):
    """(used, limit) characters this month, or None if the key may not read its subscription."""
    req = urllib.request.Request("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(r.read())
        return d["character_count"], d["character_limit"]
    except (urllib.error.URLError, KeyError, ValueError):
        return None


def lines(html):
    block = re.search(r"const VERA = \{(.*?)\n\};", html, re.S)
    if not block:
        sys.exit("VERA block not found")
    out = {}
    for key, text in re.findall(r'^\s*(\w+):"((?:[^"\\]|\\.)*)",?\s*$', block.group(1), re.M):
        out[key] = text.replace("\\'", "'").replace('\\"', '"')
    return out


def tts(key, text, voice):
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_64",
        data=json.dumps({"text": text, "model_id": MODEL, "language_code": "fr",
                         "voice_settings": {"stability": 0.5, "similarity_boost": 0.8, "style": 0.25}}).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("page", nargs="?"); ap.add_argument("out", nargs="?")
    ap.add_argument("--dry-run", action="store_true", help="list what would be generated and the cost; spend nothing")
    ap.add_argument("--quota", action="store_true", help="show the characters left this month and exit")
    ap.add_argument("--voice", default=DEFAULT_VOICE)
    ap.add_argument("--force", action="store_true", help="regenerate existing files")
    a = ap.parse_args()
    key = api_key()
    q = quota(key)
    if a.quota or not (a.page and a.out):
        print(f"{q[1] - q[0]} characters left this month ({q[0]} / {q[1]} used)" if q else "quota unavailable (key cannot read its subscription)")
        return
    out = pathlib.Path(a.out)
    todo = lines(pathlib.Path(a.page).read_text(encoding="utf-8"))
    pending = {k: t for k, t in todo.items() if a.force or not (out / f"{k}.mp3").exists()}
    cost = sum(map(len, pending.values()))
    left = f", {q[1] - q[0]} left this month" if q else ""
    print(f"{len(pending)} of {len(todo)} lines to generate, {cost} characters{left}")
    if a.dry_run:
        for k, t in pending.items():
            print(f"  {k}  ({len(t)} chars)")
        return
    if q and cost > q[1] - q[0]:
        sys.exit("Not enough characters left for all of it. Delete fewer mp3s or drop --force, then retry.")
    out.mkdir(parents=True, exist_ok=True)
    for k, text in pending.items():
        f = out / f"{k}.mp3"
        try:
            f.write_bytes(tts(key, text, a.voice))
            print(f"ok   {k}  ({len(text)} chars)")
        except urllib.error.HTTPError as e:
            print(f"FAIL {k}  {e.code} {e.read()[:200].decode(errors='replace')}")
    print(f"{len(todo)} lines, total {sum(map(len, todo.values()))} chars")


if __name__ == "__main__":
    main()
