"""Speech to text on this computer. The shell records while the person holds a key or presses the microphone, hands the
sound to this file, and gets words back. Nothing spoken is sent anywhere or kept: the sound lives in memory until it is
text. The one time the internet is used is to download the speech model, after the person said yes to its size.

The engine is sherpa-onnx (Apache-2.0). The models are Moonshine (MIT) and NVIDIA's Parakeet v3 (CC BY 4.0), and Silero
VAD (MIT) finds where speech starts and ends. Each download is checked against the fingerprint written here.

After that comes `tidy`, which is plain rules: "um" goes, "scratch that" takes back a sentence, "in London, no wait, in
Leeds" becomes "in Leeds", and names the person uses are spelled their way. When a rule isn't sure, the words stay.
"""

from __future__ import annotations

import array
import hashlib
import io
import re
import shutil
import sys
import tarfile
import threading
import time
import urllib.request
import wave
from difflib import SequenceMatcher
from pathlib import Path

from .store import Store

FROM = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
VAD = {"url": FROM + "silero_vad.int8.onnx", "bytes": 212_860, "sha256": "c36d490aff5ab924ca6c7aeec4d8f6bd3d22db6fa17611b9c5b17eae58ac3a20"}
MODELS = {
    "quick": {"name": "Quick", "does": "English. Fast on any computer.", "folder": "sherpa-onnx-moonshine-tiny-en-int8", "bytes": 107_600_538, "disk": 124_000_000,
              "sha256": "d5fe6ec4334fef36255b2a4010412cad4c007e33103fec62fb5d17cad88086f2", "by": "Moonshine tiny, by Useful Sensors, MIT licence",
              "files": ("preprocess.onnx", "encode.int8.onnx", "uncached_decode.int8.onnx", "cached_decode.int8.onnx", "tokens.txt", "LICENSE")},
    "best": {"name": "Best", "does": "English and 24 other European languages. More exact, and slower on an old computer.", "folder": "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8", "bytes": 488_140_948, "disk": 672_000_000,
             "sha256": "45894326b0394a80b928be7f80dad937e94275acd0ebbd8de356c95f4d539f9d", "by": "Parakeet TDT 0.6B v3, by NVIDIA, CC BY 4.0",
             "files": ("encoder.int8.onnx", "encoder.int8.weights", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt", "bpe.vocab", "ort.config", "README.md")},
}
RATE = 16_000
MOST = 300                     # seconds in one go
MAX_SOUND = MOST * RATE * 2 + 4096
IDLE = 300                     # seconds a loaded model stays in memory after it was last used


# ---- the words
_UM = re.compile(r"(?<![\w'-])(?:u+h*m+|u+h+|e+r+m+|a+h+m?|h+m+|mm+)(?![\w'-])", re.I)
_SCRATCH = re.compile(r"[\s,.;:-]*\b(?:scratch that|strike that|delete that|forget that last bit)\b[\s,.;:!-]*", re.I)
_TURN = re.compile(r"\s*[,.;:-][\s,.;:-]*(?:no,? wait|wait,? no|no,? sorry|sorry,? no|i mean|actually,? no|no,? actually|or rather)\b[\s,.;:-]*", re.I)
_BREAK = re.compile(r"[\s,.;:]*\bnew (line|paragraph)\b[\s,.;:]*", re.I)
_NUM = {w: 1 for w in "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand".split()}
_KINDS = [_NUM, dict.fromkeys("monday tuesday wednesday thursday friday saturday sunday today tomorrow yesterday".split(), 1),
          dict.fromkeys("january february march april may june july august september october november december".split(), 1)]


def _bare(w: str) -> str:
    return re.sub(r"[^\w]", "", w).lower()


def _kind(w: str) -> int:
    b = _bare(w)
    return 0 if b.isdigit() else next((i for i, k in enumerate(_KINDS) if b in k), -1)


def _turn_back(text: str) -> str:
    """"In London, no wait, in Leeds" is "in Leeds". Only when it is plain what the new words replace; if not, nothing is lost."""
    for _ in range(5):
        m = next((m for m in _TURN.finditer(text) if m.start() > 0), None)
        if not m:
            return text
        start = max(text.rfind(c, 0, m.start()) for c in ".!?\n") + 1
        before, after = text[start:m.start()].split(), text[m.end():].split()
        cut = -1
        if after:
            first = _bare(after[0])
            for i in range(len(before) - 1, max(-1, len(before) - 9), -1):       # the same word starts both: "in", "for", "at"
                if _bare(before[i]) == first and len(first) > 1:
                    cut = i
                    break
            if cut < 0 and before and _kind(before[-1]) >= 0 and _kind(before[-1]) == _kind(after[0]):       # "at five, no wait, six"
                cut = len(before) - 1
        if cut < 0:                                                               # not plain: keep every word, and look at the next one
            head, tail = text[:m.end()], text[m.end():]
            return head + _turn_back(tail) if tail else text
        lead = re.match(r"\s*", text[start:])[0]
        kept = " ".join(before[:cut])
        text = text[:start] + lead + (kept + " " if kept else "") + text[m.end():]
    return text


def _spell(text: str, mine: list[str], known: list[str]) -> str:
    """Names the way the person writes them: "nano nets" is Nanonets. Their own list may be a little off; the names we only
    know from their jobs have to sound the same, or be close and look like a name."""
    for sure, words in ((True, mine), (False, known)):
        for want in sorted({w.strip() for w in words if len(_bare(w)) >= 3}, key=len, reverse=True):
            goal, most = _bare(want), len(want.split()) + 2
            parts, i = re.split(r"(\s+)", text), 0
            while i < len(parts):
                for n in range(most, 0, -1):
                    span = parts[i:i + 2 * n - 1]
                    if len(span) < 2 * n - 1 or not span[0].strip():
                        continue
                    joined = "".join(span)
                    core = joined.strip(".,;:!?\"'()")
                    got = _bare(re.sub(r"['’]s$", "", core))
                    if not got or got[0] != goal[0] or re.search(r"[.,;:!?]\s", joined) or "\n" in joined:
                        continue
                    own = re.search(r"['’]s$", core)
                    if own and got + "s" == goal:                                  # "Nanonet's" sounds the same as Nanonets
                        own, got = None, goal
                    same = got == goal
                    if same and n == 1 and not sure and core.islower() and want.islower() is False and len(goal) < 5:
                        continue                                                   # "meta" and "bolt" are also words
                    close = len(goal) >= 6 and SequenceMatcher(None, got, goal, autojunk=False).ratio() >= .85 and abs(len(got) - len(goal)) <= 2
                    if same or close and (sure or n > 1 or core[:1].isupper()) and not (n == 1 and got in (goal + "s", goal[:-1])):
                        at = joined.find(core)
                        parts[i:i + 2 * n - 1] = [joined[:at] + want + (own[0] if own else "") + joined[at + len(core):]]
                        break
                i += 1
            text = "".join(parts)
    return text


def tidy(text: str, mine: list[str] | None = None, known: list[str] | None = None, short: dict[str, str] | None = None) -> str:
    """What was said, the way it would have been typed."""
    text = re.sub(r"\s+", " ", text).strip()
    while m := _SCRATCH.search(text):                          # takes back the sentence before it
        head = text[:m.start()]
        cut = max(head.rfind(c) for c in ".!?\n")
        text = (head[:cut + 1] + " " + text[m.end():]).strip()
    text = _turn_back(text)
    text = re.sub(r"\s*,\s*(?=\x00)|(?<=\x00)\s*,", "", _UM.sub("\x00", text)).replace("\x00", "")
    text = _BREAK.sub(lambda m: "\n\n" if m[1].lower() == "paragraph" else "\n", text)
    text = re.sub(r"[ \t]+([,.;:!?])", r"\1", re.sub(r"[ \t]{2,}", " ", text))
    text = re.sub(r"([,;:])\s*(?=[,.;:!?])", "", text)
    text = re.sub(r"^[\s,.;:]+", "", text).strip()
    text = _spell(text, mine or [], known or [])
    for say, put in (short or {}).items():                    # the person's own shortcuts: "my portfolio link"
        text = re.sub(r"(?<!\w)" + r"[\s,-]+".join(map(re.escape, say.split())) + r"(?!\w)", lambda m, put=put: put, text, flags=re.I)
    return re.sub(r"(^|[.!?]\s+|\n)([a-z])", lambda m: m[1] + m[2].upper(), text) if text else ""


def learned(heard: str, sent: str) -> list[str]:
    """Names the person spelled differently before sending. One word for one word, close in sound, and written like a name."""
    a, b = heard.split(), sent.split()
    out = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, [_bare(x) for x in a], [_bare(x) for x in b], autojunk=False).get_opcodes():
        if tag != "replace" or i2 - i1 > 3 or j2 - j1 != 1:
            continue
        new, old = b[j1].strip(".,;:!?\"'()"), _bare("".join(a[i1:i2]))
        if len(new) >= 4 and re.search(r"[A-Z]", new) and SequenceMatcher(None, old, _bare(new), autojunk=False).ratio() >= .6 and _bare(new) != old:
            out.append(new)
    return out


def sound(data: bytes) -> list[float]:
    """A recording as numbers. One channel, 16 bits, 16,000 a second: what the shell makes."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, RATE):
                raise ValueError("That recording is in a form Propelo can't read.")
            s = array.array("h", w.readframes(w.getnframes()))
    except (wave.Error, EOFError) as e:
        raise ValueError("That recording is damaged.") from e
    if sys.byteorder == "big":
        s.byteswap()
    return [x / 32768 for x in s]


# ---- the engine
class Voice:
    def __init__(self, store: Store, folder: str | Path, names=lambda: [], opener=None):
        self.store, self.folder, self.names, self.open = store, Path(folder), names, opener or urllib.request.urlopen
        self._lock, self._stop = threading.Lock(), threading.Event()
        self._ear, self._which, self._used = None, "", 0.0
        self.getting: dict | None = None
        self.trouble = self.broken = ""

    def _conf(self) -> dict:
        return {"model": "", "words": [], "short": {}, **(self.store.get("voice") or {})}

    def _here(self, which: str) -> bool:
        d = self.folder / MODELS[which]["folder"]
        return all((d / f).is_file() for f in MODELS[which]["files"]) and (self.folder / "silero_vad.int8.onnx").is_file()

    def why(self) -> str:
        """Why it can't work on this computer at all, or nothing."""
        try:
            import sherpa_onnx  # noqa: F401
            return ""
        except Exception as e:  # noqa: BLE001 - missing, or made for another kind of computer
            self.broken = f"{type(e).__name__}: {e}"[:400]          # for whoever looks into it, never shown as the message
            return "Speech to text isn't part of this build."

    def public(self) -> dict:
        c = self._conf()
        return {"ready": bool(c["model"]) and self._here(c["model"]) and not self.why(), "model": c["model"], "why": self.why(), "broken": self.broken, "getting": self.getting, "trouble": self.trouble,
                "words": c["words"], "short": [{"say": k, "put": v} for k, v in c["short"].items()], "most": MOST,
                "models": [{"id": k, "name": m["name"], "does": m["does"], "bytes": m["bytes"], "disk": m["disk"], "by": m["by"], "here": self._here(k)} for k, m in MODELS.items()]}

    # ---- getting a model
    def get(self, which: str) -> dict:
        """The person pressed Download, with the size in front of them."""
        if which not in MODELS:
            raise ValueError("Choose one of the two.")
        if self.getting:
            raise ValueError("One is being downloaded already.")
        if why := self.why():
            raise ValueError(why)
        if self._here(which):
            self.store.put("voice", {**self._conf(), "model": which})
            return self.public()
        m = MODELS[which]
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        if shutil.disk_usage(self.folder).free < m["bytes"] + m["disk"] + 200_000_000:
            raise ValueError(f"There isn't enough room on this computer. It needs {round((m['bytes'] + m['disk']) / 1e6)} MB while it is being set up.")
        self._stop.clear()
        self.getting, self.trouble = {"id": which, "done": 0, "total": m["bytes"] + VAD["bytes"], "step": "Downloading"}, ""

        def work():
            part, fresh = self.folder / "download.part", self.folder / "unpack.part"
            try:
                self._fetch(VAD, self.folder / "silero.part")
                (self.folder / "silero.part").replace(self.folder / "silero_vad.int8.onnx")
                self._fetch({"url": FROM + m["folder"] + ".tar.bz2", **m}, part)
                self.getting = {**self.getting, "step": "Unpacking"}
                self._unpack(part, m, fresh)
                shutil.rmtree(self.folder / m["folder"], ignore_errors=True)
                fresh.replace(self.folder / m["folder"])
                self.store.put("voice", {**self._conf(), "model": which})
                self.store.log("voice", "done", f"Speech to text is ready. The {m['name']} model is on this computer, and what you say stays here.")
            except InterruptedError:
                pass
            except Exception as e:  # noqa: BLE001 - said to the person, whatever it was
                self.trouble = str(e) if isinstance(e, ValueError) else "The download didn't finish. Check your internet connection and try again."
            finally:
                for p in (part, self.folder / "silero.part"):
                    p.unlink(missing_ok=True)
                shutil.rmtree(fresh, ignore_errors=True)
                self.getting = None
        threading.Thread(target=work, daemon=True).start()
        return self.public()

    def _fetch(self, what: dict, to: Path) -> None:
        got, sum_ = 0, hashlib.sha256()
        with self.open(urllib.request.Request(what["url"], headers={"User-Agent": "Propelo Desktop"}), timeout=30) as r, to.open("wb") as f:
            while block := r.read(1 << 16):                 # small pieces, so a slow line still shows that it is moving
                if self._stop.is_set():
                    raise InterruptedError
                got += len(block)
                if got > what["bytes"]:
                    raise ValueError("The download isn't the file Propelo expected, so it was thrown away.")
                sum_.update(block)
                f.write(block)
                self.getting = {**self.getting, "done": self.getting["done"] + len(block)}
        if got < what["bytes"]:
            raise ConnectionError
        if sum_.hexdigest() != what["sha256"]:
            raise ValueError("The download isn't the file Propelo expected, so it was thrown away.")

    def _unpack(self, part: Path, m: dict, to: Path) -> None:
        """Only the files we know by name, each written by us. A path inside the archive is never followed."""
        shutil.rmtree(to, ignore_errors=True)
        to.mkdir(mode=0o700)
        with tarfile.open(part, "r|bz2") as t:
            for x in t:
                if self._stop.is_set():
                    raise InterruptedError
                name = x.name.split("/", 1)[-1]
                if x.isfile() and name in m["files"] and x.name == f"{m['folder']}/{name}":
                    with t.extractfile(x) as src, (to / name).open("wb") as out:
                        shutil.copyfileobj(src, out, 1 << 20)
        if missing := [f for f in m["files"] if not (to / f).is_file()]:
            raise ValueError(f"The download is missing {missing[0]}, so it was thrown away.")

    def stop(self) -> dict:
        self._stop.set()
        return self.public()

    def remove(self, which: str) -> dict:
        if which not in MODELS:
            raise ValueError("Choose one of the two.")
        with self._lock:
            if self._which == which:
                self._ear, self._which = None, ""
            shutil.rmtree(self.folder / MODELS[which]["folder"], ignore_errors=True)
        c = self._conf()
        if c["model"] == which:
            self.store.put("voice", {**c, "model": next((k for k in MODELS if self._here(k)), "")})
        return self.public()

    def save(self, b: dict) -> dict:
        c = self._conf()
        if "words" in b:
            c["words"] = list(dict.fromkeys(w for x in b["words"][:500] if (w := re.sub(r"\s+", " ", str(x)).strip()[:80])))
        if "short" in b:
            c["short"] = {s[:80]: str(x["put"])[:2000] for x in b["short"][:200] if (s := re.sub(r"[^\w\s'-]|\s+", " ", str(x.get("say", ""))).strip().lower()) and str(x.get("put", "")).strip()}
        if b.get("model") in MODELS and self._here(b["model"]):
            c["model"] = b["model"]
        self.store.put("voice", c)
        return self.public()

    def learn(self, heard: str, sent: str) -> list[str]:
        new = [w for w in learned(heard[:20_000], sent[:20_000]) if w not in self._conf()["words"]][:5]
        if new:
            self.save({"words": [*new, *self._conf()["words"]]})
        return new

    # ---- hearing
    def _load(self, which: str):
        import sherpa_onnx as so
        d, cores = self.folder / MODELS[which]["folder"], 2
        p = lambda n: str(d / n)  # noqa: E731
        if which == "quick":
            return so.OfflineRecognizer.from_moonshine(preprocessor=p("preprocess.onnx"), encoder=p("encode.int8.onnx"), uncached_decoder=p("uncached_decode.int8.onnx"), cached_decoder=p("cached_decode.int8.onnx"), tokens=p("tokens.txt"), num_threads=cores)
        return so.OfflineRecognizer.from_transducer(encoder=p("encoder.int8.onnx"), decoder=p("decoder.int8.onnx"), joiner=p("joiner.int8.onnx"), tokens=p("tokens.txt"), model_type="nemo_transducer", num_threads=cores)

    def _speech(self, x: list[float]) -> list[list[float]]:
        """The parts with somebody talking in them, none longer than the models can take."""
        import sherpa_onnx as so
        v = so.VadModelConfig()
        v.silero_vad.model = str(self.folder / "silero_vad.int8.onnx")
        v.silero_vad.threshold, v.silero_vad.min_silence_duration, v.silero_vad.min_speech_duration, v.silero_vad.max_speech_duration = .4, .6, .12, 20
        v.sample_rate = RATE
        vad, out, n = so.VoiceActivityDetector(v, buffer_size_in_seconds=60), [], v.silero_vad.window_size
        for i in range(0, len(x), n):
            vad.accept_waveform(x[i:i + n] if i + n <= len(x) else x[i:] + [0.0] * (n - len(x) + i))
            while not vad.empty():
                out.append((vad.front.start, len(vad.front.samples)))
                vad.pop()
        vad.flush()
        while not vad.empty():
            out.append((vad.front.start, len(vad.front.samples)))
            vad.pop()
        pad = RATE // 5                                      # the first sound of a word is quiet: take a little from before it
        return [x[max(0, s - pad):s + k + pad] for s, k in out]

    def warm(self) -> None:
        """Load the model while the person is still talking, so the words come sooner."""
        def work():
            with self._lock:
                self._ready()
        if self.public()["ready"]:
            threading.Thread(target=work, daemon=True).start()

    def _ready(self):
        which = self._conf()["model"]
        if self._which != which or self._ear is None:
            self._ear, self._which = self._load(which), which
        self._used = time.monotonic()
        threading.Timer(IDLE + 1, self._rest).start() if not getattr(self, "_timer", False) else None
        self._timer = True
        return self._ear

    def _rest(self) -> None:
        """Give the memory back when nobody has spoken for a while."""
        with self._lock:
            left = self._used + IDLE - time.monotonic()
            if left > 0:
                t = threading.Timer(left + 1, self._rest)
                t.daemon = True
                t.start()
            else:
                self._ear, self._which, self._timer = None, "", False

    def hear(self, data: bytes) -> dict:
        """A recording in, the words out. The sound is dropped as soon as this returns."""
        if not self.public()["ready"]:
            raise ValueError(self.why() or "Speech to text needs its model first. Download it in Settings.")
        x = sound(data)
        if len(x) > (MOST + 1) * RATE:
            raise ValueError(f"That's longer than {MOST // 60} minutes. Say it in parts.")
        began = time.monotonic()
        with self._lock:
            ear, said = self._ready(), []
            for part in self._speech(x):
                s = ear.create_stream()
                s.accept_waveform(RATE, part)
                ear.decode_stream(s)
                said.append(s.result.text.strip())
        raw, c = " ".join(t for t in said if t), self._conf()
        text = tidy(raw, c["words"], self.names(), c["short"])
        return {"text": text, "raw": raw, "seconds": round(len(x) / RATE, 1), "took": round(time.monotonic() - began, 2), "say": "" if text else "I didn't hear anything. Try again, a little closer to the microphone."}

    def delete_everything(self) -> None:
        self._stop.set()
        with self._lock:
            self._ear, self._which = None, ""
            shutil.rmtree(self.folder, ignore_errors=True)

    def api(self, method: str, path: str, body) -> dict | None:
        route = (method, path.removeprefix("/v1/voice"))
        if route == ("GET", ""):
            return self.public()
        if route == ("PUT", ""):
            return self.save(body())
        if route == ("POST", "/get"):
            return self.get(str(body().get("id") or ""))
        if route == ("POST", "/stop"):
            return self.stop()
        if route == ("POST", "/remove"):
            return self.remove(str(body().get("id") or ""))
        if route == ("POST", "/warm"):
            self.warm()
            return {"ok": True}
        if route == ("POST", "/learn"):
            b = body()
            return {"learned": self.learn(str(b.get("heard") or ""), str(b.get("sent") or ""))}
        return None
