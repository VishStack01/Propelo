"""Speech to text on the person's own computer: the words are tidied by rules that never lose any, the model is checked
before it is used, and nothing spoken is kept or sent."""

import array
import hashlib
import io
import json
import math
import os
import tarfile
import time
import wave
from pathlib import Path

import pytest

from propelo.desktop import voice as V
from propelo.desktop.store import Store
from propelo.desktop.voice import RATE, Voice, learned, sound, tidy


@pytest.mark.parametrize(("said", "typed"), [
    ("Um, find me, uh, remote jobs in the United States, no wait, in Ireland.", "Find me remote jobs in Ireland."),
    ("Um, find me, ah, remote jobs in the United States. No wait in Ireland.", "Find me remote jobs in Ireland."),
    ("Jobs in London have no wait in Ireland", "Jobs in London have no wait in Ireland"),               # no pause before it, so it isn't one
    ("Send it to Asha, no wait, call her instead.", "Send it to Asha, no wait, call her instead."),       # not plain what it replaces: every word stays
    ("I can start at five, no wait, six on Monday", "I can start at six on Monday"),
    ("The interview is on Tuesday, sorry, no, Thursday.", "The interview is on Thursday."),
    ("Tell them I built it alone. Scratch that. Tell them my team built it.", "Tell them my team built it."),
    ("Open Northwind. I like the role, scratch that, I love the role.", "Open Northwind. I love the role."),
    ("I mean what I say.", "I mean what I say."),
    ("It was hard, I mean, really hard.", "It was hard, I mean, really hard."),                         # not a correction, so it stays
    ("There is no wait for the visa", "There is no wait for the visa"),
    ("Dear Maria new paragraph thank you for your time new line Asha", "Dear Maria\n\nThank you for your time\nAsha"),
    ("The umbrella company, Uhuru, is in Ahmedabad.", "The umbrella company, Uhuru, is in Ahmedabad."),
    ("Hmm.", ""), ("", ""), ("um uh", ""), ("find jobs", "Find jobs")])
def test_what_was_said_is_written_the_way_it_would_have_been_typed(said, typed):
    assert tidy(said) == typed


@pytest.mark.parametrize("said", [
    "Write to the recruiter at Nano Nets today.", "Write to the recruiter at Nano-Nets today.", "Write to the recruiter at NanoNets today.", "Write to the recruiter at nano nets today."])
def test_names_are_spelled_the_persons_way(said):
    assert tidy(said, ["Nanonets"]) == "Write to the recruiter at Nanonets today."
    assert tidy(said, [], ["Nanonets"]) == "Write to the recruiter at Nanonets today."


def test_names_are_not_forced_on_ordinary_words():
    known = ["Notion", "Stripe", "Bolt", "Linear", "Trail", "Meta", "Remote", "Deel", "Canonical"]
    for text in ("The motion was carried and the stripes were bolted on.", "I deal with remote teams.", "Follow the trail. It is a linear process.", "A meta question about canonical forms."):
        assert tidy(text, [], known).lower() == text.lower()
    assert tidy("Apply to Nana Nets's role, and Nanonet's page.", ["Nanonets"]) == "Apply to Nanonets's role, and Nanonets page."
    assert tidy("Ask nano. Nets are for fishing.", ["Nanonets"]) == "Ask nano. Nets are for fishing."


def test_shortcuts_are_the_persons_own():
    assert tidy("Here is my portfolio link, thanks.", short={"my portfolio link": "https://asha.example/work?a=1\\2"}) == "Here is https://asha.example/work?a=1\\2, thanks."


def test_a_name_corrected_once_is_remembered():
    assert learned("Write to Nana Nets today please", "Write to Nanonets today please") == ["Nanonets"]
    assert learned("Write to them today", "Write to Maria today") == []                 # another word, not another spelling
    assert learned("I like the job", "I love the job") == [] and learned("", "Hello There") == []


def clip(seconds=1.0, tone=0, rate=RATE, channels=1) -> bytes:
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(array.array("h", [int(9000 * math.sin(i * tone * 2 * math.pi / rate)) if tone else 0 for i in range(int(seconds * rate) * channels)]).tobytes())
    return b.getvalue()


def test_only_sound_in_the_one_form_is_taken():
    assert len(sound(clip(.5))) == RATE // 2
    for bad in (b"", b"RIFF", clip(rate=44_100), clip(channels=2)):
        with pytest.raises(ValueError, match="recording"):
            sound(bad)


# ---- getting a model
class Web:
    """Stands in for GitHub's downloads."""

    def __init__(self):
        self.files, self.asked, self.slow = {}, [], 0

    def __call__(self, req, timeout=0):
        self.asked.append(req.full_url)
        data, slow = io.BytesIO(self.files[req.full_url]), self.slow

        class Answer(io.BytesIO):
            def read(self, n=-1):
                time.sleep(slow)
                return data.read(min(n, 4096))
        return Answer()


def pack(m, extra=(), leave=()):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:bz2") as t:
        for name in [n for n in m["files"] if n not in leave] + list(extra):
            data, i = os.urandom(3000), tarfile.TarInfo(name if "/" in name else f"{m['folder']}/{name}")
            i.size = len(data)
            t.addfile(i, io.BytesIO(data))
    return b.getvalue()


@pytest.fixture()
def got(tmp_path, monkeypatch):
    web = Web()

    def make(data, vad=b"v" * 500):
        m = {**V.MODELS["quick"], "bytes": len(data), "disk": 1, "sha256": hashlib.sha256(data).hexdigest()}
        monkeypatch.setattr(V, "MODELS", {"quick": m, "best": V.MODELS["best"]})
        monkeypatch.setattr(V, "VAD", {"url": V.VAD["url"], "bytes": len(vad), "sha256": hashlib.sha256(vad).hexdigest()})
        web.files = {V.FROM + m["folder"] + ".tar.bz2": data, V.VAD["url"]: vad}
        v = Voice(Store(tmp_path / "p.db"), tmp_path / "voice", opener=web)
        monkeypatch.setattr(v, "why", lambda: "")
        v.web = web
        return v
    return make


def done(v, seconds=10):
    end = time.monotonic() + seconds
    while v.getting:
        assert time.monotonic() < end
        time.sleep(.01)
    return v.public()


def test_a_model_is_downloaded_once_checked_and_unpacked_by_name(got, tmp_path):
    v = got(pack(V.MODELS["quick"], ["../../outside.txt", "extra.sh", "/tmp/propelo-evil"]))
    assert v.public()["ready"] is False and v.web.asked == []                       # nothing is fetched until the person asks
    with pytest.raises(ValueError, match="needs its model first"):
        v.hear(clip())
    assert v.get("quick")["getting"]["total"] > 500
    p = done(v)
    assert p["ready"] and p["model"] == "quick" and p["trouble"] == ""
    home = tmp_path / "voice" / V.MODELS["quick"]["folder"]
    assert {f.name for f in home.iterdir()} == set(V.MODELS["quick"]["files"]) and not (tmp_path / "outside.txt").exists() and not Path("/tmp/propelo-evil").exists()
    assert sorted(f.name for f in (tmp_path / "voice").iterdir()) == sorted([home.name, "silero_vad.int8.onnx"])
    n = len(v.web.asked)
    v.get("quick")
    assert len(v.web.asked) == n and all(u.startswith("https://github.com/k2-fsa/sherpa-onnx/releases/") for u in v.web.asked)
    assert v.remove("quick")["ready"] is False and not home.exists()


@pytest.mark.parametrize("how", ["changed", "short", "long", "missing"])
def test_a_download_that_is_not_the_expected_file_is_thrown_away(got, tmp_path, how):
    m = V.MODELS["quick"]
    v = got(pack(m, leave=["tokens.txt"] if how == "missing" else []))
    url = next(u for u in v.web.files if u.endswith(".bz2"))
    d = v.web.files[url]
    v.web.files[url] = {"changed": d[:-1] + bytes([d[-1] ^ 1]), "short": d[:-50], "long": d + b"x", "missing": d}[how]
    v.get("quick")
    p = done(v)
    assert not p["ready"] and p["model"] == "" and ("internet connection" if how == "short" else "thrown away") in p["trouble"]
    assert [f.name for f in (tmp_path / "voice").iterdir()] == ["silero_vad.int8.onnx"]


def test_a_download_can_be_stopped(got, tmp_path):
    v = got(pack(V.MODELS["quick"]))
    v.web.slow = .05
    v.get("quick")
    with pytest.raises(ValueError, match="being downloaded already"):
        v.get("quick")
    v.stop()
    p = done(v)
    assert not p["ready"] and p["trouble"] == "" and not (tmp_path / "voice" / "download.part").exists()


def test_words_and_shortcuts_are_kept_and_everything_can_be_deleted(got, tmp_path):
    v = got(pack(V.MODELS["quick"]))
    v.save({"words": ["Nanonets", " Nanonets ", "", "Trail  AI"], "short": [{"say": "My Portfolio!", "put": "https://a.example"}, {"say": "", "put": "x"}]})
    assert v.public()["words"] == ["Nanonets", "Trail AI"] and v.public()["short"] == [{"say": "my portfolio", "put": "https://a.example"}]
    assert v.learn("ask yipet data about it", "ask YipitData about it") == ["YipitData"] and v.public()["words"][0] == "YipitData"
    v.get("quick")
    done(v)
    v.delete_everything()
    assert not (tmp_path / "voice").exists()


def test_the_real_downloads_are_named_with_their_size_and_fingerprint():
    for m in (*V.MODELS.values(), V.VAD):
        assert m["bytes"] > 1000 and len(m["sha256"]) == 64 and int(m["sha256"], 16)
    assert "cc by" in V.MODELS["best"]["by"].lower() and "mit" in V.MODELS["quick"]["by"].lower()


# ---- the real thing, where its model has been downloaded (PROPELO_VOICE names the folder)
real = pytest.mark.skipif(not os.environ.get("PROPELO_VOICE"), reason="set PROPELO_VOICE to a folder with a model in it")


@real
def test_real_speech_becomes_words(tmp_path):
    v = Voice(Store(tmp_path / "p.db"), os.environ["PROPELO_VOICE"], lambda: ["Nanonets", "Northwind"])
    for which in [k for k in V.MODELS if v._here(k)]:
        v.save({"model": which, "words": ["Nanonets"]})
        for f, want in json.loads((Path(os.environ["PROPELO_VOICE"]) / "clips.json").read_text()).items():
            got = v.hear((Path(os.environ["PROPELO_VOICE"]) / f).read_bytes())
            print(which, got["seconds"], got["took"], "|", got["text"])
            assert all(w.lower() in got["text"].lower() for w in want), (which, f, got)
        assert v.hear(clip(2))["text"] == "" and "didn't hear" in v.hear(clip(2))["say"]
        assert v.hear(clip(2, tone=440))["text"] == ""                                   # a hum isn't words
