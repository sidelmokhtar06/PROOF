#!/usr/bin/env python3
"""Generate Vera's voice lines as mp3 files with ElevenLabs.

Reads the VERA = { key:"text", ... } block from the PROOF page's js/vera.js and writes
<out_dir>/<key>.mp3 for every line. The API key is read from .env
(ELEVENLABS_API_KEY=sk_...) and never ends up in the page.

Usage:
    python3 tools/make_voice.py frontend/prototype/js/vera.js frontend/prototype/voix/ [--voice VOICE_ID] [--force]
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
    ap.add_argument("page"); ap.add_argument("out")
    ap.add_argument("--voice", default=DEFAULT_VOICE)
    ap.add_argument("--force", action="store_true", help="regenerate existing files")
    a = ap.parse_args()
    key, out = api_key(), pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    todo = lines(pathlib.Path(a.page).read_text(encoding="utf-8"))
    for k, text in todo.items():
        f = out / f"{k}.mp3"
        if f.exists() and not a.force:
            continue
        try:
            f.write_bytes(tts(key, text, a.voice))
            print(f"ok   {k}  ({len(text)} chars)")
        except urllib.error.HTTPError as e:
            print(f"FAIL {k}  {e.code} {e.read()[:200].decode(errors='replace')}")
    print(f"{len(todo)} lines, total {sum(map(len, todo.values()))} chars")


if __name__ == "__main__":
    main()
