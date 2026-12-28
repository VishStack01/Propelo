"""Speak to the packaged runtime and read what it wrote down.

    python desktop/audit/probe_voice.py <path to propelo-runtime> [<a 16,000 a second WAV of the sentences>]

The computer's own voice (macOS `say`, Windows speech) says two sentences. The packaged runtime downloads its model the
way it does for a person, checks it, and turns them into words. It needs the internet for the download, and shows that
the words come without it: nothing but 127.0.0.1 is asked for them. A made-up voice is not a person with an accent in a
noisy room; that is tried by people. Run by the `desktop` workflow on every system.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

TOKEN = "p" * 40
SAY = "Find data analyst jobs in London that sponsor a visa. My notice period is thirty days."


def speak(to: Path) -> None:
    if sys.platform == "darwin":
        subprocess.run(["say", "-r", "165", "-o", str(to), "--file-format=WAVE", "--data-format=LEI16@16000", SAY], check=True)
    else:
        script = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                  "$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono); "
                  f"$s.SetOutputToWaveFile('{to}', $f); $s.Speak('{SAY}'); $s.Dispose()")
        subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)


def main() -> int:
    home = Path(tempfile.mkdtemp())
    clip = Path(sys.argv[2]) if len(sys.argv) > 2 else home / "say.wav"
    if len(sys.argv) < 3:
        speak(clip)
    env = {k: v for k, v in os.environ.items() if not k.startswith("SSL_CERT")}
    p = subprocess.Popen([sys.argv[1], "--data-dir", str(home / "data"), "--ephemeral-keys"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={**env, "PROPELO_DESKTOP_TOKEN": TOKEN})
    try:
        port = json.loads(p.stdout.readline().split(" ", 1)[1])["port"]

        def call(method, path, body=None, raw=None):
            req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, data=raw if raw is not None else json.dumps(body).encode() if body is not None else None, headers={"Authorization": f"Bearer {TOKEN}"})
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                return json.loads(e.read())
        shelf = [s["name"] for s in call("GET", "/v1/skills")["skills"] if s["on"]]
        assert len(shelf) == 5, f"Propelo's own skills are missing from the packaged program: {shelf}"
        v = call("GET", "/v1/voice")
        assert v["why"] == "" and not v["ready"], v
        assert "needs its model first" in call("POST", "/v1/voice/hear", raw=clip.read_bytes())["error"]
        t = time.time()
        v = call("POST", "/v1/voice/get", {"id": "quick"})
        while v.get("getting") and time.time() - t < 600:
            time.sleep(1)
            v = call("GET", "/v1/voice")
        print(f"model: {'ready' if v.get('ready') else v} after {time.time() - t:.0f} s")
        assert v["ready"], v
        for n in ("first", "again"):
            h = call("POST", "/v1/voice/hear", raw=clip.read_bytes())
            print(f"{n}: {h.get('seconds')} s of speech in {h.get('took')} s: {h.get('text') or h}")
        low = h["text"].lower()
        missing = [w for w in ("data analyst", "london", "visa", "notice period") if w not in low]
        assert not missing, f"not heard: {missing}"
        sound = clip.read_bytes()
        loud = max((sound[i:i + 2000] for i in range(44, len(sound) - 2000, 2000)), key=lambda part: len(set(part)))       # a piece with a voice in it: silence is zeros, and zeros are everywhere
        kept = [str(f) for f in (home / "data").rglob("*") if f.is_file() and (f.suffix in (".wav", ".part") or loud in f.read_bytes())]
        assert not kept, f"the sound was kept: {kept}"
        return 0
    finally:
        p.stdin.close()
        p.wait(20)


if __name__ == "__main__":
    sys.exit(main())
