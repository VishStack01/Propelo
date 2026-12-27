"""Sending an email from inside the app. No real provider is ever reached: a stand-in keeps count of what it took."""

import json
import threading
import time

import pytest
from mail_provider import Provider
from test_desktop_hunt import PROFILE, feed_server, h  # noqa: F401 - fixtures
from test_desktop_hunt import find as search

from propelo.desktop import keys as keystore
from propelo.desktop import mail as M
from propelo.desktop.engine import NeedsYou, Refused
from propelo.desktop.mail import Mail
from propelo.desktop.team import Team


def find(h):  # noqa: F811
    h.save_profile(PROFILE)
    search(h)


def wait(yes, seconds=8):
    end = time.monotonic() + seconds
    while not yes():
        assert time.monotonic() < end, "never happened"
        time.sleep(.02)


@pytest.fixture()
def provider():
    p = Provider()
    yield p
    p.close()


@pytest.fixture()
def mail(h, provider):  # noqa: F811
    from propelo.desktop.engine import Engine
    m = Mail(h.store, Engine(h.store), h, keystore.MemoryKeys(), Team(h.store, h))
    provider.stand_in(m)
    m.sites = []
    h.opener = lambda u: m.sites.append(u) or True
    return m


def join(mail, provider, kind="google", **how):
    mail.connect(kind)
    provider.person(mail.sites[-1], **how)
    wait(lambda: mail._door is None)


def draft(mail, to="lena@northwind.example", subject="Data Analyst", body="Hello Lena,\n\nI'd like to talk.\n\nAsha", **more):
    m = mail.write()
    return mail.change({"id": m["id"], "to": to, "subject": subject, "body": body, **more})


def row(mail, mid):
    return next(m for m in mail.public()["messages"] if m["id"] == mid)


def press(mail, m):
    """Send, on exactly what the window shows."""
    return mail.send(m["id"], row(mail, m["id"])["seal"])


# ---- connecting
@pytest.mark.parametrize("kind", ["google", "microsoft"])
def test_connecting_asks_only_to_send_and_keeps_the_key_out_of_the_file(mail, provider, kind):
    join(mail, provider, kind)
    asked = provider.asked[-1]
    assert asked["code_challenge_method"] == "S256" and asked["redirect_uri"].startswith(("http://127.0.0.1:", "http://localhost:"))
    assert not any(w in asked["scope"].lower() for w in ("read", "modify", "compose", "mail.google.com"))
    a = mail.public()["account"]
    assert a["address"] == "asha@example.com" and a["ready"] and a["name"] == {"google": "Gmail", "microsoft": "Outlook"}[kind]
    kept = json.dumps(mail.store._q("SELECT * FROM settings")) + json.dumps(mail.store.export_all(), default=str)
    assert mail.keys.get("mail") and mail.keys.get("mail") not in kept and "not-a-secret" not in kept
    assert "not-a-secret" not in json.dumps(mail.public()) and mail.keys.get("mail") not in json.dumps(mail.public())


def test_an_answer_that_isnt_from_this_sign_in_is_ignored(mail, provider):
    mail.connect("google")
    assert provider.person(mail.sites[-1], state="somebody-else") == 404 and provider.person(mail.sites[-1], state="é") == 404
    assert not mail.account() and mail._door                    # still waiting for the real one
    assert provider.person(mail.sites[-1]) == 200
    wait(lambda: mail._door is None)
    assert mail.account()


def test_saying_no_leaving_the_box_out_and_walking_away_connect_nothing(mail, provider):
    join(mail, provider, yes=False)
    assert not mail.account() and "didn't give permission" in mail.public()["told"]
    provider.scope = "openid email"
    join(mail, provider)
    assert not mail.account() and not mail.keys.get("mail") and "left out" in mail.public()["told"]
    mail.wait = .2
    mail.connect("google")
    wait(lambda: mail._door is None)
    assert "stopped waiting" in mail.public()["told"]


def test_without_a_registration_it_says_so_and_opens_nothing(mail):
    mail.save_client("google", "", "")
    with pytest.raises(ValueError, match="isn't registered with Google yet"):
        mail.connect("google")
    assert mail.sites == [] and [k["ready"] for k in mail.public()["kinds"]] == [False, True]


def test_disconnecting_forgets_the_key_and_tells_google(mail, provider):
    join(mail, provider)
    assert "forget the permission" in mail.disconnect() and len(provider.revoked) == 1
    assert not mail.account() and not mail.keys.get("mail")
    m = draft(mail)
    assert row(mail, m["id"])["why"] == "Connect your email first."


# ---- sending
@pytest.mark.parametrize("kind", ["google", "microsoft"])
def test_one_press_sends_exactly_what_was_shown_once(mail, provider, kind):
    join(mail, provider, kind)
    m = draft(mail, subject="Größe und Data Analyst", body="Hello Lena,\n\nZoë here, ₹ and all.\n\nAsha")
    press(mail, m)
    [got] = provider.taken
    assert (got["To"], got["From"], got["Subject"]) == ("lena@northwind.example", "asha@example.com", "Größe und Data Analyst")
    assert got.get_content().replace("\r\n", "\n").strip() == "Hello Lena,\n\nZoë here, ₹ and all.\n\nAsha"
    now = row(mail, m["id"])
    assert now["state"] == "sent" and now["from"] == "asha@example.com" and now["sentAt"]
    with pytest.raises(ValueError, match="sent already"):
        mail.send(m["id"], "anything")
    with pytest.raises(ValueError, match="can't be changed"):
        mail.change({"id": m["id"], "body": "other"})
    [task] = mail.store._q("SELECT * FROM tasks WHERE kind='mail'")
    [step] = mail.engine.steps(task["id"])
    assert task["state"] == "done" and step["state"] == "done" and step["proof"]["by"] == mail.account()["name"]
    assert "Hello Lena" not in json.dumps(step)                   # the record says who and when, and holds no copy of the letter


def test_the_engine_alone_never_sends(mail, provider):
    join(mail, provider)
    m = draft(mail)
    t = mail.engine.begin("mail", "sneaky", about=m["id"])
    with pytest.raises(NeedsYou):
        mail.engine.do(t["id"], "mail.send", {"message": m["id"], "to": m["to"], "seal": row(mail, m["id"])["seal"]})
    assert provider.taken == []


def test_words_that_changed_after_the_look_are_not_sent(mail, provider):
    join(mail, provider)
    m = draft(mail)
    seen = row(mail, m["id"])["seal"]
    mail.change({**m, "body": "Something else entirely"})
    with pytest.raises(ValueError, match="changed since you looked"):
        mail.send(m["id"], seen)
    assert provider.taken == [] and row(mail, m["id"])["state"] == "draft"


def test_two_presses_at_once_send_one(mail, provider):
    join(mail, provider)
    m, said = draft(mail), []
    shown = row(mail, m["id"])["seal"]

    def go():
        try:
            mail.send(m["id"], shown)
            said.append("sent")
        except ValueError as e:
            said.append(str(e))
    ts = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(provider.taken) == 1 and said.count("sent") == 1


@pytest.mark.parametrize("change,why", [
    ({"to": ""}, "Add the address"), ({"to": "lena"}, "one address"), ({"to": "a@b.example, c@d.example"}, "one address"), ({"to": "Lena <lena@x.example>"}, "one address"),
    ({"to": "no-reply@northwind.example"}, "Nobody reads"), ({"to": "noreply@northwind.example"}, "Nobody reads"), ({"subject": " "}, "subject and a message"), ({"body": "\n"}, "subject and a message"),
    ({"body": "Hello [their name],\nI'd like to talk."}, "still says [their name]"), ({"resume": True}, "Add your resume first"),
])
def test_what_isnt_ready_is_named_and_not_sent(mail, provider, change, why):
    join(mail, provider)
    m = draft(mail, **change)
    assert why in row(mail, m["id"])["why"]
    with pytest.raises(ValueError):
        press(mail, m)
    assert provider.taken == []


def test_nothing_can_slip_an_extra_line_into_the_top_of_an_email(mail, provider):
    join(mail, provider)
    m = draft(mail, subject="Hello\r\nBcc: everyone@example.com", to="lena@northwind.example")
    press(mail, m)
    assert provider.taken[0]["Bcc"] is None and provider.taken[0]["Subject"] == "Hello Bcc: everyone@example.com"
    assert "one address" in row(mail, draft(mail, to="lena@x.example\nBcc: b@x.example")["id"])["why"]


def test_the_same_words_dont_go_to_the_same_person_twice_and_a_day_has_an_end(mail, provider):
    join(mail, provider)
    press(mail, draft(mail))
    assert "already sent exactly this" in row(mail, draft(mail)["id"])["why"]
    for n in range(M.A_DAY - 1):
        press(mail, draft(mail, to=f"p{n}@x.example"))
    assert len(provider.taken) == M.A_DAY and "in a day is the most" in row(mail, draft(mail, to="one@more.example")["id"])["why"]


def test_trying_it_on_yourself_needs_no_filled_in_name(mail, provider):
    join(mail, provider)
    press(mail, draft(mail, to="asha@example.com", body="Hello [their name], a test"))
    assert len(provider.taken) == 1


# ---- when it goes wrong
def test_a_refusal_means_it_was_not_sent_and_can_be_tried_again(mail, provider):
    join(mail, provider)
    provider.mood = "refuse"
    m = draft(mail)
    press(mail, m)
    now = row(mail, m["id"])
    assert now["state"] == "draft" and "Daily limit reached" in now["say"] and "Nothing was sent" in now["say"] and provider.taken == []
    provider.mood = "ok"
    press(mail, m)
    assert len(provider.taken) == 1 and row(mail, m["id"])["state"] == "sent"


@pytest.mark.parametrize("mood", ["drop", "broken"])
def test_when_nobody_knows_it_asks_and_never_sends_again_by_itself(mail, provider, mood):
    join(mail, provider)
    provider.mood = mood
    m = draft(mail)
    press(mail, m)
    assert row(mail, m["id"])["state"] == "unsure" and "Sent folder" in row(mail, m["id"])["say"]
    provider.mood, before = "ok", len(provider.taken)
    with pytest.raises(ValueError):
        mail.send(m["id"], "x")
    with pytest.raises(ValueError, match="whether it went"):
        mail.remove(m["id"])
    args = {"message": m["id"], "to": m["to"], "seal": "x"}
    t = mail.engine.begin("mail", "again", about=m["id"])
    mail.engine.grant(t["id"], "mail.send", args, "a test")
    with pytest.raises(Refused, match="never happens twice"):
        mail.engine.do(t["id"], "mail.send", args)
    assert len(provider.taken) == before
    mail.settle(m["id"], mood == "drop")
    if mood == "drop":
        assert row(mail, m["id"])["state"] == "sent"
        return
    press(mail, m)
    assert row(mail, m["id"])["state"] == "sent" and len(provider.taken) == before + 1


def test_an_old_key_is_renewed_and_a_withdrawn_one_asks_you_to_sign_in(mail, provider):
    join(mail, provider)
    provider.keys.clear()
    press(mail, draft(mail))
    assert len(provider.taken) == 1
    provider.keys.clear()
    provider.refresh.clear()
    m = draft(mail, to="other@x.example")
    press(mail, m)
    now = row(mail, m["id"])
    assert now["state"] == "draft" and "sign in again" in now["say"] and now["why"] == "Connect your email first." and len(provider.taken) == 1


@pytest.mark.parametrize("left,state", [("doing", "unsure"), ("done", "sent"), ("ready", "draft")])
def test_after_a_crash_it_knows_or_asks(mail, provider, left, state):
    from propelo.desktop.engine import Engine
    join(mail, provider)
    m = draft(mail)
    seal = row(mail, m["id"])["seal"]
    mail._put({**mail._one(m["id"]), "state": "sending"})
    t = mail.engine.begin("mail", "Email", about=m["id"])
    args = {"message": m["id"], "to": m["to"], "seal": seal}
    if left != "ready":
        mail.engine.grant(t["id"], "mail.send", args, "you")
        mail.engine.do(t["id"], "mail.send", args)
        mail.store._q("UPDATE steps SET state=? WHERE task=?", (left, t["id"]))
    again = Mail(mail.store, Engine(mail.store), mail.hunt, mail.keys)
    assert row(again, m["id"])["state"] == state
    third = Mail(mail.store, Engine(mail.store), mail.hunt, mail.keys)       # and it stays so
    assert row(third, m["id"])["state"] == state


# ---- the words it starts you with
def test_a_draft_about_a_job_says_only_what_is_true(mail, h, provider):  # noqa: F811
    find(h)
    j = h.store.hunt_jobs("found")[0]
    h.store.put("hunt:details", {"first_name": "Asha", "last_name": "Menon"})
    m = mail.write(j["id"], "first")
    assert j["title"] in m["body"] and j["company"] in m["body"] and "I would like to apply" in m["body"] and "Asha Menon" in m["body"]
    assert "my resume" not in m["body"] and not m["resume"] and m["to"] == ""               # no resume here, so nothing is said about one
    assert "[their name]" in row(mail, m["id"])["why"] or "address" in row(mail, m["id"])["why"] or "Connect" in row(mail, m["id"])["why"]
    with pytest.raises(ValueError):
        mail.write("nothing", "first")
    import base64
    h.save_resume("cv.txt", base64.b64encode(b"Data analyst. SQL and Tableau dashboards for three years. " * 3).decode())
    m = mail.write("b-analyst", "first")
    assert "asks for SQL and Tableau, and my resume shows" in m["body"] and "Python" not in m["body"] and m["resume"]


def test_only_addresses_the_posting_itself_gives_are_offered(mail, h):  # noqa: F811
    find(h)
    j = h.store.hunt_jobs("found")[0]
    j["description"] = "Write to hiring@northwind.example. Replies come from no-reply@northwind.example."
    h.store.hunt_save(j, "found")
    assert mail.known(j["id"]) == ["hiring@northwind.example"]


def test_a_likely_scam_is_marked(mail, h):  # noqa: F811
    find(h)
    assert row(mail, mail.write("f-scam", "first")["id"])["risk"] and not row(mail, mail.write("b-analyst", "first")["id"])["risk"]


def test_the_resume_goes_along_when_you_say_so(mail, h, provider):  # noqa: F811
    import base64
    h.save_resume("Asha CV.txt", base64.b64encode(b"Asha Menon, analyst. SQL and Tableau at Northwind for three years.").decode())
    join(mail, provider)
    press(mail, draft(mail, resume=True))
    [part] = list(provider.taken[0].iter_attachments())
    assert part.get_filename() == "Asha CV.txt" and b"Tableau" in part.get_content()


def test_a_follow_up_that_went_out_is_ticked_off(mail, h, provider):  # noqa: F811
    from datetime import datetime, timedelta, timezone
    find(h)
    join(mail, provider)
    j = h.store.hunt_jobs("found")[0]
    h.move(j["id"], "approved")
    h.move(j["id"], "applied")
    j = h.store.hunt_job(j["id"])
    j["appliedAt"] = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()
    h.store.hunt_save(j, "applied")
    m = mail.write(j["id"], "follow")
    assert "I applied for" in m["body"]
    m = mail.change({**m, "to": "lena@northwind.example", "body": m["body"].replace("[their name]", "Lena").replace("[your name]", "Asha")})
    press(mail, m)
    assert [f["done"] for f in h.store.hunt_job(j["id"])["followUps"]] == [True, False]


def test_everything_goes_when_everything_is_deleted(mail, provider):
    join(mail, provider)
    draft(mail)
    assert mail.store.export_all()["emails"] and mail.store.export_all()["emailAccount"]
    mail.delete_everything()
    mail.store.delete_everything()
    assert not mail.keys.get("mail") and not mail.keys.get("mail-client-google") and mail.public()["messages"] == []


class Store2560:
    """Windows' credential store: an entry holds 2,560 bytes and no more."""
    def __init__(self):
        self.d = {}

    def get_password(self, s, n):
        return self.d.get(n)

    def set_password(self, s, n, v):
        if len(v.encode("utf-16-le")) > 2560:
            raise OSError("The stub received bad data")
        self.d[n] = v

    def delete_password(self, s, n):
        del self.d[n]


def test_a_long_key_fits_in_the_windows_store_and_leaves_nothing_behind():
    k = keystore.OSKeys.__new__(keystore.OSKeys)
    k._k, k.piece = Store2560(), 1200
    long = "".join(chr(65 + i % 26) for i in range(4100))
    for v in (long, "short", long[:2500], "x" * 1200):
        k.set("mail", v)
        assert k.get("mail") == v
    assert list(k._k.d) == ["mail"]
    k.set("mail", long)
    del k._k.d["mail.1"]
    assert k.get("mail") == ""                                     # a piece is missing: signing in again beats a broken key
    k.delete("mail")
    k.piece = 0
    with pytest.raises(keystore.KeyStoreError):
        k.set("mail", long)


def test_a_key_that_cannot_be_kept_is_said_and_connects_nothing(mail, provider, monkeypatch):
    def no(name, value):
        raise keystore.KeyStoreError("This computer's credential store didn't keep it.")
    monkeypatch.setattr(mail.keys, "set", no)
    join(mail, provider)
    assert not mail.account() and "didn't keep it" in mail.public()["told"]


def test_the_release_build_puts_the_registrations_in(tmp_path):
    import importlib.util
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location("build_runtime", root / "desktop" / "build_runtime.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    f = tmp_path / "c.json"
    f.write_text((root / "propelo" / "data" / "mail_clients.json").read_text(encoding="utf-8"), encoding="utf-8")
    before = f.read_text(encoding="utf-8")
    assert b.mail_clients({}, f) == [] and f.read_text(encoding="utf-8") == before
    assert '"id": ""' in before and before.count('"secret": ""') == 2                       # none is ever in the repository
    assert b.mail_clients({"PROPELO_MICROSOFT_CLIENT_ID": "abc"}, f) == ["microsoft"]
    assert json.loads(f.read_text(encoding="utf-8"))["microsoft"]["id"] == "abc"
