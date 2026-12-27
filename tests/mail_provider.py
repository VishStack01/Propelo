"""A stand-in for Google and Microsoft. It keeps their rules that matter here: the code is good once and only with the
secret that belongs to it, a key runs out, and a message is counted at the moment it is taken."""

import base64
import hashlib
import json
import secrets
import threading
import urllib.parse
import urllib.request
from email import message_from_bytes
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Provider:
    def __init__(self, address="asha@example.com"):
        self.address, self.taken, self.asked, self.mood, self.codes, self.refresh, self.keys, self.revoked = address, [], [], "ok", {}, set(), set(), []
        self.scope = None                       # what the person ticked, when it isn't everything
        me = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def say(self, code, body):
                raw = json.dumps(body).encode() if body is not None else b""
                self.send_response(code)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                kind, _, what = self.path.partition("?")[0].strip("/").partition("/")
                if what == "token":
                    return self.say(*me.token(kind, dict(urllib.parse.parse_qsl(raw.decode()))))
                if what == "revoke":
                    me.revoked.append(raw.decode())
                    return self.say(200, {})
                if (self.headers.get("Authorization") or "")[7:] not in me.keys:
                    return self.say(401, {"error": {"message": "Invalid Credentials"}})
                if me.mood == "refuse":
                    return self.say(403, {"error": {"message": "Daily limit reached"}})
                if me.mood == "broken":
                    return self.say(503, {"error": {"message": "Backend error"}})
                assert self.headers["Content-Type"] == {"google": "message/rfc822", "microsoft": "text/plain"}[kind]
                me.taken.append(message_from_bytes(raw if kind == "google" else base64.b64decode(raw), policy=default))
                if me.mood == "drop":           # it took the message, and the line went dead before it could say so
                    return self.connection.close()
                return self.say(200, {"id": "m1", "threadId": "t1"}) if kind == "google" else self.say(202, None)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.base = f"http://127.0.0.1:{self.srv.server_port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()

    def stand_in(self, mail):
        for k, v in mail.kinds.items():
            v.update(auth=f"{self.base}/{k}/auth", token=f"{self.base}/{k}/token", send=f"{self.base}/{k}/send", revoke=v["revoke"] and f"{self.base}/{k}/revoke")
            mail.save_client(k, "client-for-the-tests", "not-a-secret" if k == "google" else "")

    def token(self, kind, f):
        assert f["client_id"] == "client-for-the-tests" and (f.get("client_secret") == "not-a-secret") == (kind == "google")
        if f["grant_type"] == "authorization_code":
            q = self.codes.pop(f["code"], None)
            proof = base64.urlsafe_b64encode(hashlib.sha256(f["code_verifier"].encode()).digest()).rstrip(b"=").decode()
            if not q or q["redirect_uri"] != f["redirect_uri"] or q["code_challenge"] != proof:
                return 400, {"error": "invalid_grant"}
            scope = self.scope or q["scope"]
        elif f["refresh_token"] not in self.refresh:
            return 400, {"error": "invalid_grant"}
        else:
            scope = "x"
        key, again = secrets.token_hex(8), secrets.token_hex(8)
        self.keys.add(key)
        self.refresh.add(again)
        who = base64.urlsafe_b64encode(json.dumps({"email": self.address}).encode()).rstrip(b"=").decode()
        return 200, {"access_token": key, "refresh_token": again, "expires_in": 3600, "scope": scope, "id_token": f"h.{who}.s"}

    def person(self, url, yes=True, state=None):
        """What the person's browser does: they agree on the provider's page, and it sends them back to the app."""
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        self.asked.append(q)
        code = secrets.token_hex(8)
        self.codes[code] = q
        back = {"code": code} if yes else {"error": "access_denied"}
        at = q["redirect_uri"].replace("localhost", "127.0.0.1") + "/?" + urllib.parse.urlencode({**back, "state": state or q["state"]})
        try:
            with urllib.request.urlopen(at, timeout=5) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
