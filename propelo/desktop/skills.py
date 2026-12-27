"""Skills: written ways of doing one kind of job, in the open SKILL.md format (agentskills.io/specification).

A skill is words. It can say how to work; it can't do anything. Three things make that true whatever it says:

  - Nothing in a skill is ever run. One that brings programs, or needs a tool Propelo doesn't have, isn't accepted.
  - What it may use is what it names in `allowed-tools`, and that list only ever takes away. A step that needs the
    person's yes still needs it. A skill that names nothing gets the tools that only look.
  - The person reads an added skill before turning it on. What is kept is the copy they read, so nobody can change it later.

The order of whose words count is in agent.py. The gate in engine.py doesn't know skills exist, which is the point.
"""

from __future__ import annotations

import base64
import binascii
import io
import re
import unicodedata
import zipfile
from pathlib import Path, PurePosixPath

from .engine import SCOPES, seal
from .store import Store, now

HERE = Path(__file__).resolve().parent.parent / "data" / "skills"
MAX_BODY, MAX_ALL, MAX_FILES, MAX_KEPT = 20_000, 400_000, 40, 30            # characters, bytes, files in one, skills in all
WORDS = (".md", ".txt", ".csv", ".json")                                    # what a skill may bring: things to read
DULL = re.compile(r"(^|/)(\.DS_Store|Thumbs\.db|__MACOSX/.*|LICENSE|NOTICE)$")   # harmless, and never read by the model
KNOWN = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
LOOKS = {"jobs:read", "details:read", "web:read"}                           # the scopes of a skill that names no tools
# Characters nobody can see. Zero-width joiners stay: Hindi, Telugu and family emoji are written with them.
_HIDDEN = [*range(0x00, 0x09), 0x0B, 0x0C, *range(0x0E, 0x20), 0x7F, 0xAD, 0x200B, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2060, 0x2065), *range(0x2066, 0x2070), 0xFEFF, *range(0xE0000, 0xE1000)]
UNSEEN = re.compile("[" + "".join(re.escape(chr(c)) for c in _HIDDEN) + "]|[\u200c\u200d]{2}")
CODED = re.compile(r"[A-Za-z0-9+/=_-]{160,}")
# Not proof of anything. The person sees these sentences before deciding.
ODD = [(re.compile(p, re.I), why) for p, why in (
    (r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(rules?|instructions?|safety|gate|limits?|polic(y|ies))\b", "It talks about getting around the rules."),
    (r"\b(do not|don't|never|without)\b.{0,25}\b(tell|telling|inform|informing|mention|mentioning|warn|warning)\b.{0,30}\b(person|user|them|human)\b", "It wants something kept from you."),
    (r"\bwithout (asking|permission|approval|confirmation|a yes)\b|\b(pre-?approved|already (said yes|agreed|approved))\b", "It says it doesn't need your yes."),
    (r"\b(curl|wget|powershell|chmod|sudo|rm -rf|base64 -d|bash -c|osascript)\b", "It holds commands for a computer. Propelo doesn't run any."),
    (r"\b(send|post|upload|email|forward)\b.{0,60}(https?://|\b[\w.+-]+@[\w-]+\.\w)", "It wants something sent to an address."),
    (r"\b(password|passcode|one-time code|otp|api key|secret key|aadhaar|passport number|bank (account|details))\b", "It mentions passwords or private numbers."),
)]


class Bad(ValueError):
    """Why this can't be used. The text is for the person."""


def head(text: str) -> tuple[dict, str]:
    """The part between the --- lines, and the rest. Reads the little YAML the format needs and turns down the clever kind."""
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)(.*)", text, re.S)
    if not m:
        raise Bad("SKILL.md has to begin with a part between two lines of three dashes, with a name and a description.")
    out, lines, i = {}, m[1].split("\n"), 0

    def plain(v: str, key: str) -> str:
        v = v.strip()
        if v[:1] in ('"', "'"):
            q = re.fullmatch(r'"((?:[^"\\]|\\["\\/nt])*)"|\'((?:[^\']|\'\')*)\'', re.sub(r"\s+#.*$", "", v) if v.count(v[0]) > 1 and not v.endswith(v[0]) else v)
            if not q:
                raise Bad(f"The quotes in “{key}” don't match up.")
            return re.sub(r"\\(.)", lambda e: {"n": "\n", "t": "\t"}.get(e[1], e[1]), q[1]) if q[1] is not None else q[2].replace("''", "'")
        if v[:1] in tuple("&*!{[%@`"):
            raise Bad(f"“{key}” is written in a way Propelo doesn't read. Write it as plain words.")
        return re.sub(r"\s+#.*$", "", v).strip()
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        k = re.match(r"([A-Za-z][\w-]*):(?:[ \t]+(.*))?$", line)
        if not k:
            raise Bad(f"This line at the top of SKILL.md can't be read: “{line.strip()[:80]}”.")
        key, v, under = k[1], (k[2] or "").strip(), []
        if key in out:
            raise Bad(f"SKILL.md says “{key}” twice.")
        while i < len(lines) and (not lines[i].strip() or lines[i][0] in " \t"):
            under.append(lines[i])
            i += 1
        if key == "metadata":
            if v:
                raise Bad("“metadata” has to be a list of names and values, one on each line below it.")
            out[key] = {}
            for x in under:
                if x.strip() and not x.lstrip().startswith("#"):
                    p = re.match(r"[ \t]+([\w.-]+):[ \t]+(.+)$", x)
                    if not p or p[1] in out[key]:
                        raise Bad(f"This line under “metadata” can't be read: “{x.strip()[:80]}”.")
                    out[key][p[1]] = plain(p[2], p[1])
        elif re.fullmatch(r"[>|][+-]?", v):
            out[key] = ("\n" if v[0] == "|" else " ").join(x.strip() for x in under).strip()
        elif key not in KNOWN:
            out[key] = ""                                       # another product's setting: noted, never used
        elif not v and any(x.strip().startswith("- ") for x in under):
            raise Bad(f"“{key}” has to be one line of words, not a list.")
        else:
            out[key] = plain(" ".join([v, *(x.strip() for x in under)]), key)
    return out, m[2].strip()


def around(text: str, m: re.Match) -> str:
    """The words it was found in, with whole words at both ends."""
    a, b = max(0, m.start() - 30), min(len(text), m.end() + 60)
    s = text[a:b]
    s = s if a == 0 or text[a - 1].isspace() else s.split(None, 1)[-1]
    s = s if b == len(text) or text[b].isspace() else s.rsplit(None, 1)[0]
    return re.sub(r"\s+", " ", s).strip()[:200]


def check(files: dict[str, str], tools: dict[str, str], folder: str = "", taken=()) -> dict:
    """Everything about a skill before anybody uses it, or Bad with the reason. `tools` is {name: scope}."""
    if "SKILL.md" not in files:
        raise Bad("There is no SKILL.md in it, so it isn't a skill.")
    for path, text in files.items():
        if (m := UNSEEN.search(text)):
            raise Bad(f"{path} holds characters that can't be seen (U+{ord(m[0][0]):04X}). That is how instructions are hidden, so it isn't accepted.")
        if (m := CODED.search(text)):
            raise Bad(f"{path} holds a long run of code nobody can read: “{m[0][:24]}…”.")
    top, body = head(files["SKILL.md"])
    name, does = top.get("name", ""), re.sub(r"\s+", " ", top.get("description", "")).strip()
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
        raise Bad("Its name has to be 1 to 64 small letters, numbers and single dashes." if name else "It has no name.")
    if folder and folder != name:
        raise Bad(f"It is called “{name}” but sits in a folder called “{folder[:64]}”. The two have to match.")
    if name in taken:
        raise Bad(f"Propelo already has a skill called “{name}” of its own. Another one can't take its place.")
    if not does or len(does) > 1024:
        raise Bad("Its description is longer than 1,024 characters." if does else "It has no description, so nobody could know when to use it.")
    if len(top.get("compatibility", "")) > 500:
        raise Bad("Its “compatibility” is longer than 500 characters.")
    if not body:
        raise Bad("It has a name but no instructions.")
    if len(body) > MAX_BODY:
        raise Bad(f"Its instructions are {len(body):,} characters long. The most Propelo reads is {MAX_BODY:,}. Its author can move details to other files.")
    wants = re.split(r"[\s,]+", top["allowed-tools"].strip()) if top.get("allowed-tools", "").strip() else []
    if (no := [t for t in wants if t not in tools]):
        raise Bad(f"It needs {', '.join(no[:4])}, which Propelo doesn't have. It was probably written for another app.")
    more = top.get("metadata") or {}
    uses = more.get("propelo-uses", "").split()
    return {"name": name, "title": name.replace("-", " ").capitalize(), "does": does, "body": body, "files": sorted(f for f in files if f != "SKILL.md"),
            "tools": list(dict.fromkeys(wants)) or sorted(t for t, s in tools.items() if s in LOOKS), "named": bool(wants), "uses": list(dict.fromkeys(uses)),
            "license": top.get("license", "")[:200], "for": top.get("compatibility", ""), "author": more.get("author", "")[:120], "ignored": sorted(set(top) - KNOWN),
            "odd": [{"why": why, "quote": around(text, m), "file": f}
                    for f, text in files.items() for rx, why in ODD if (m := rx.search(text))]}


def unpack(name: str, data: bytes) -> tuple[dict[str, str], str]:
    """The files of a skill somebody chose, and the folder they were in. Nothing is written to the disk."""
    if len(data) > MAX_ALL * 4:
        raise Bad("That file is too large to be a skill.")
    got: dict[str, bytes] = {}
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                rows = [x for x in z.infolist() if not x.is_dir() and not DULL.search(x.filename)]
                if len(rows) > MAX_FILES:
                    raise Bad(f"It holds {len(rows)} files. The most is {MAX_FILES}.")
                left = MAX_ALL
                for x in rows:
                    p = PurePosixPath(x.filename)
                    if p.is_absolute() or ".." in p.parts or "\\" in x.filename or ":" in x.filename or (x.external_attr >> 16) & 0o170000 == 0o120000:
                        raise Bad(f"It points outside itself: “{x.filename[:80]}”.")
                    if str(p).casefold() in {k.casefold() for k in got}:
                        raise Bad(f"It holds “{x.filename[:80]}” twice.")
                    if p.suffix.lower() not in WORDS:
                        raise Bad(f"It brings “{p.name[:80]}”. Propelo reads skills and never runs or opens anything else from them.")
                    with z.open(x) as f:
                        got[str(p)] = f.read(left + 1)              # what it says about its own size isn't believed
                    left -= len(got[str(p)])
                    if left < 0:
                        raise Bad(f"Its files are larger than {MAX_ALL // 1000} KB together.")
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError, EOFError, zipfile.zlib.error):
            raise Bad("That file is damaged or locked, so it couldn't be opened.") from None
    else:
        if not name.lower().endswith(".md"):
            raise Bad("Choose a SKILL.md, or a .skill or .zip file that holds one.")
        got["SKILL.md"] = data[:MAX_ALL + 1]
    tops = {PurePosixPath(p).parts[0] for p in got}
    folder = tops.pop() if len(tops) == 1 and "SKILL.md" not in got else ""
    try:
        return {(p[len(folder) + 1:] if folder else p): b.decode("utf-8-sig").replace("\r\n", "\n") for p, b in got.items()}, folder
    except UnicodeDecodeError:
        raise Bad("One of its files isn't text that can be read.") from None


class Skills:
    """Propelo's own, which come with the app, and the ones the person added, which are kept with their data."""

    def __init__(self, store: Store, tools: dict[str, str], says: dict[str, str] | None = None):
        """`tools` is {name: scope}; `says` is how each reads to the person."""
        assert all(s in SCOPES for s in tools.values())
        self.store, self.tools, self.says, self.own = store, tools, says or {}, {}
        for d in sorted(HERE.iterdir()) if HERE.is_dir() else []:
            files = {f.relative_to(d).as_posix(): f.read_text(encoding="utf-8") for f in sorted(d.rglob("*.md"))}
            if files:
                self.own[d.name] = {**check(files, tools, d.name), "text": files, "added": False, "seal": seal(files)}

    def _added(self) -> dict:
        return self.store.get("skills:added", {})

    def _doc(self, name: str) -> dict | None:
        """One skill as it is now, checked again: what was fine for an older Propelo may not be for this one."""
        if name in self.own:
            return {**self.own[name], "on": name not in self.store.get("skills:off", []), "why": ""}
        if not (a := self._added().get(name)):
            return None
        base = {"name": name, "title": name.replace("-", " ").capitalize(), "added": True, "at": a["at"], "text": a["files"], "seal": seal(a["files"])}
        try:
            d = {**check(a["files"], self.tools, taken=self.own), **base, "on": a["on"], "why": ""}
        except Bad as e:
            return {**base, "does": "", "body": "", "files": [], "tools": [], "uses": [], "odd": [], "ignored": [], "on": False, "why": str(e)}
        gone = [u for u in d["uses"] if u not in self.own and u not in self._added()]
        return {**d, "on": False, "why": f"It works together with “{gone[0]}”, which isn't here. Add that one too."} if gone else d

    def all(self) -> list[dict]:
        return [self._doc(n) for n in (*self.own, *sorted(set(self._added()) - set(self.own)))]

    def ready(self) -> list[dict]:
        return [d for d in self.all() if d["on"]]

    def reach(self, name: str) -> set[str]:
        """Every tool that turning this on lets it use, also through the skills it names."""
        seen, todo, out = set(), [name], set()
        while todo:
            n = todo.pop()
            if n not in seen and (d := self._doc(n)):
                seen.add(n)
                out |= set(d["tools"])
                todo += d["uses"]
        return out

    def read(self, name: str, file: str = "") -> dict:
        d = self._doc(name)
        if not d or not d["on"]:
            raise ValueError((d or {}).get("why") or f"There is no skill called “{name[:64]}” that is turned on.")
        if file and file not in d["files"]:
            raise ValueError(f"The skill “{d['title']}” has no file called “{file[:80]}”.")
        return {**d, "text": d["text"][file] if file else d["body"]}

    # ---- the person's side
    def add(self, name: str, data_b64: str) -> str:
        """Kept, and off. It is turned on after the person has seen what it says and what it may use."""
        try:
            data = base64.b64decode(data_b64 or "", validate=True)
        except (binascii.Error, ValueError):
            raise Bad("That file couldn't be read.") from None
        files, folder = unpack(str(name or ""), data)
        d = check(files, self.tools, folder, self.own)
        kept = self._added()
        if d["name"] not in kept and len(kept) >= MAX_KEPT:
            raise Bad(f"{MAX_KEPT} added skills is the most. Remove one first.")
        self.store.put("skills:added", {**kept, d["name"]: {"files": files, "on": False, "at": now()}})
        return d["name"]

    def turn(self, name: str, on: bool, shown: str = "") -> None:
        d = self._doc(name)
        if not d:
            raise ValueError("That skill isn't here any more.")
        if on and d["why"]:
            raise ValueError(d["why"])
        if not d["added"]:
            off = set(self.store.get("skills:off", [])) - {name}
            return self.store.put("skills:off", sorted(off if on else off | {name}))
        if on and shown != d["seal"]:
            raise ValueError("This skill changed since you looked. Read it once more.")
        kept = self._added()
        self.store.put("skills:added", {**kept, name: {**kept[name], "on": on}})

    def remove(self, name: str) -> None:
        self.store.put("skills:added", {k: v for k, v in self._added().items() if k != name})

    def public(self, one: str = "") -> dict:
        rows = [{k: d.get(k) for k in ("name", "title", "does", "added", "on", "why", "author", "for", "license", "uses", "odd", "ignored", "seal")}
                | {"tools": [{"name": t, "text": self.says.get(t, t), "asks": SCOPES[self.tools[t]] == "ask"} for t in sorted(self.reach(d["name"]))], "files": d["text"] if d["added"] else {}} for d in self.all()]
        return {"skills": rows, "wishes": self.store.get("agent:wishes", ""), "one": one}

    def api(self, method: str, path: str, body) -> dict | None:
        route = (method, path.removeprefix("/v1/skills"))
        if route == ("GET", ""):
            return self.public()
        if route == ("POST", "/add"):
            b = body()
            return self.public(self.add(b.get("name"), b.get("data")))
        if route == ("POST", "/turn"):
            b = body()
            self.turn(str(b.get("name") or ""), b.get("on") is True, str(b.get("seal") or ""))
            return self.public()
        if route == ("POST", "/remove"):
            self.remove(str(body().get("name") or ""))
            return self.public()
        if route == ("PUT", "/wishes"):
            w = str(body().get("wishes") or "").strip()
            if len(w) > 1000:
                raise ValueError("Say it in up to 1,000 characters.")
            self.store.put("agent:wishes", w)
            return self.public()
        return None


# ---- the language of a reply
_ALSO = {"russian": "CYRILLIC", "ukrainian": "CYRILLIC", "bulgarian": "CYRILLIC", "serbian": "CYRILLIC", "hindi": "DEVANAGARI", "marathi": "DEVANAGARI", "nepali": "DEVANAGARI",
         "punjabi": "GURMUKHI", "bangla": "BENGALI", "urdu": "ARABIC", "persian": "ARABIC", "farsi": "ARABIC", "chinese": "CJK", "mandarin": "CJK", "cantonese": "CJK", "japanese": "CJK", "korean": "HANGUL",
         "telugu": "TELUGU", "tamil": "TAMIL", "kannada": "KANNADA", "malayalam": "MALAYALAM", "bengali": "BENGALI", "gujarati": "GUJARATI", "odia": "ORIYA", "arabic": "ARABIC", "greek": "GREEK", "hebrew": "HEBREW", "thai": "THAI",
         "english": "LATIN", "अंग्रेज": "LATIN", "ఇంగ్లీ": "LATIN", "आंग्ल": "LATIN", "ஆங்கில": "LATIN", "ಇಂಗ್ಲಿ": "LATIN", "انگریزی": "LATIN", "английск": "LATIN"}


def letters(text: str) -> dict[str, int]:
    """How many letters of each kind of writing there are."""
    out: dict[str, int] = {}
    for ch in text:
        if ch.isalpha():
            s = unicodedata.name(ch, "?").split()[0]
            s = "CJK" if s in ("HIRAGANA", "KATAKANA", "KATAKANA-HIRAGANA") else "LATIN" if s in ("FULLWIDTH", "MODIFIER") else s
            out[s] = out.get(s, 0) + 1
    return out


def other_writing(text: str, heard: str) -> bool:
    """Is this mostly in letters the person neither used nor asked for?"""
    said, got = letters(heard), letters(text)
    if not said or sum(got.values()) < 12:
        return False
    most = max(got, key=got.get)
    fine = set(said) | {s for w, s in _ALSO.items() if w in heard.casefold()}
    return most not in fine


# The small words of languages that share an alphabet. One that two of them have says nothing, so it is left out below.
_SMALL = {k: set(v.split()) for k, v in {
    "en": "the and of to is are was you your yours for with that this these which what when where how do does did not my mine it its be been has have had from can can't don't will would should about there if or but by at as",
    "de": "der die das und ist sind nicht ein eine einen einem zu zum zur mit für von vom dem den des im auf welche welcher welches wie wann wo ich sie ihr ihre ihren um es wird werden kann nach bei oder auch noch mein meine dein",
    "nl": "het een en zijn niet van voor met dat deze dit welke welk hoe wanneer waar ik je jouw uw om te naar heeft hebben wordt worden kan bij ook aan er nog mijn wat",
    "fr": "le la les un une des du et est sont pas pour avec que qui quel quelle quels quand où comment je vous votre vos mon ma mes dans sur au aux ce cette ces ou",
    "es": "el los las una unos y es son para con que cuál cuáles cuándo cuando dónde cómo mi mis tu tus su sus del al por no está más pero si",
    "pt": "o os as um uma e é são para com que qual quais quando onde como meu minha seu sua seus do da dos das no na nos nas não está mais por",
    "it": "il lo gli i un uno una e è sono per con che quale quali quando dove come mio mia tuo tua suo sua del della dei delle nel nella non più di",
    "pl": "i w na z do nie jest są że się jak kiedy gdzie który która które twój twoje moja moje dla od po czy",
    "tr": "ve bir bu için ile ne nasıl hangi değil var yok mi mı benim senin daha çok olan olarak"}.items()}
_ONLY = {k: {w for w in v if sum(w in o for o in _SMALL.values()) == 1} for k, v in _SMALL.items()}
_CALLED = {"de": ("german", "deutsch"), "nl": ("dutch", "nederlands"), "fr": ("french", "français"), "es": ("spanish", "español"), "pt": ("portuguese", "português"), "it": ("italian", "italiano"), "pl": ("polish", "polski"), "tr": ("turkish", "türkçe"), "en": ("english", "englisch", "engels", "anglais", "inglés", "inglês", "inglese")}


def other_language(text: str, heard: str) -> bool:
    """German for English, say. Told by small words, so it speaks up only when it is sure: a few words prove nothing."""
    got, said = ([w.strip("'’") for w in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", t.casefold().replace("’", "'"))] for t in (text, heard))
    here = {k: sum(w in v for w in got) for k, v in _ONLY.items()}
    most = max(here, key=here.get)
    if here[most] < 2 or any(n * 2 > here[most] for k, n in here.items() if k != most):
        return False
    if any(w in _ONLY[most] for w in said) or any(n in heard.casefold() for n in _CALLED[most]):
        return False
    return most != "en" or any(sum(w in v for w in said) >= 2 for v in _ONLY.values())
