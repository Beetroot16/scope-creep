"""The team's shared record of calls, in Supabase.

Everyone signs in with their own Google account, on the game page or on the
dashboard. The key in .env only identifies the project; what an account may do
is decided by the rules in supabase/migrations.
"""
import base64
import hashlib
import io
import json
import os
import secrets
import threading
import time
import wave
from pathlib import Path
from urllib.parse import urlencode

import httpx
import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / "private"
SESSION = PRIVATE / "session.json"      # who is signed in on the dashboard
SENDING = threading.Lock()


class TeamError(Exception):
    pass


class Team:
    def __init__(self):
        load_dotenv(ROOT / ".env")
        self.url, self.key = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
        if not self.url or not self.key:
            raise TeamError("Put SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY in backend/.env first.")
        self.fixed = None
        self.http = httpx.Client(base_url=self.url, timeout=30, headers={"apikey": self.key})
        try:                                    # a wrong key lets Google sign-in start and then quietly never finish
            refused = self.http.get("/auth/v1/settings", timeout=10).status_code in (401, 403)
        except httpx.HTTPError:
            refused = False                     # offline: the first real request will say so
        if refused:
            raise TeamError("Supabase refused SUPABASE_PUBLISHABLE_KEY for this SUPABASE_URL. Copy the publishable key again "
                            "(Supabase dashboard > Project settings > API keys) into backend/.env.")

    # ---- signing in ----

    def _keep(self, answer):
        session = {"url": self.url, "access": answer["access_token"], "refresh": answer["refresh_token"],
                   "until": time.time() + answer["expires_in"], "user": answer["user"]["id"], "email": answer["user"]["email"]}
        PRIVATE.mkdir(exist_ok=True)
        fresh = SESSION.with_suffix(f".{os.getpid()}")
        fresh.touch(mode=0o600)
        fresh.write_text(json.dumps(session))
        fresh.replace(SESSION)
        return session

    def sign_in_link(self, back):
        """Where to send the browser to sign in with Google, and the proof needed when it comes back."""
        proof = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).rstrip(b"=").decode()
        return f"{self.url}/auth/v1/authorize?" + urlencode({"provider": "google", "redirect_to": back, "code_challenge": challenge,
                                                             "code_challenge_method": "s256", "prompt": "select_account"}), proof

    def signed_in(self, code, proof):
        answer = self.http.post("/auth/v1/token?grant_type=pkce", json={"auth_code": code, "code_verifier": proof})
        if answer.status_code >= 400:
            raise TeamError(f"Could not sign in: {self._why(answer)}")
        self._keep(answer.json())

    def player(self, token):
        """The same project, acting as the person signed in on the game page."""
        if not isinstance(token, str) or not token:
            raise TeamError("Sign in with Google first.")
        them = Team()
        them.fixed = {"access": token}
        user = them.ask("GET", "/auth/v1/user").json()
        them.fixed.update(user=user["id"], email=user["email"])
        return them

    def session(self):
        """A session with time left. The server and the dashboard share the file, so either may have renewed it."""
        if self.fixed:
            return self.fixed
        for attempt in range(2):
            try:
                session = json.loads(SESSION.read_text())
            except (OSError, ValueError):
                break
            if session["url"] != self.url:
                break
            if session["until"] > time.time() + 60:
                return session
            answer = self.http.post("/auth/v1/token?grant_type=refresh_token", json={"refresh_token": session["refresh"]})
            if answer.is_success:
                return self._keep(answer.json())
            time.sleep(0.5)
        raise TeamError("You are not signed in. Open the dashboard and sign in with Google.")

    @staticmethod
    def _why(answer):
        try:
            data = answer.json()
            return data.get("msg") or data.get("message") or data.get("error_description") or str(data)[:200]
        except ValueError:
            return f"{answer.status_code} {answer.text[:200]}"

    def ask(self, method, path, **kwargs):
        headers = {"Authorization": "Bearer " + self.session()["access"], **kwargs.pop("headers", {})}
        try:
            answer = self.http.request(method, path, headers=headers, **kwargs)
        except httpx.HTTPError as error:
            raise TeamError(f"Could not reach Supabase: {error}")
        if answer.status_code >= 400:
            raise TeamError(self._why(answer))
        return answer

    def account(self):
        """Who is signed in: id, name, admin, and tokens left (None for an admin: no limit). Opens the account the first time."""
        return self.ask("POST", "/rest/v1/rpc/my_account", json={}).json()

    def me(self):
        """The signed-in admin's name. Fails for anyone else."""
        account = self.account()
        if not account["admin"]:
            raise TeamError(f"{self.session()['email']} is not in the admins table. Ask the project owner to add it.")
        return account["name"]

    # ---- calls ----

    def start(self, id, scenario, code, public, ticket):
        """Return the database timestamp. The hold ticket never goes to the browser or recording."""
        return self.ask("POST", "/rest/v1/rpc/reserve_call", json={
            "call_id": id, "scenario_id": scenario, "version_info": code, "is_public": public, "ticket": ticket},
            timeout=10).json()

    def settle(self, id, ticket, played):
        for attempt in range(2):
            try:
                ok = self.ask("POST", "/rest/v1/rpc/settle_call",
                              json={"held_id": id, "ticket": ticket, "played": played}, timeout=5).json()
                if not ok:
                    raise TeamError("The call reservation has expired.")
                return
            except TeamError:
                if attempt:
                    raise

    def campaign(self):
        return self.ask("POST", "/rest/v1/rpc/my_campaign", json={}, timeout=8).json()

    @staticmethod
    def proof():
        """What shows the database that a result comes from a game server, not from a player's own browser. Never sent to the page.
        For a server with another Sarvam key, put the SHA-256 of this in the game_servers table, or its scores stay off the leaderboard."""
        key = os.environ.get("SARVAM_API_KEY", "").strip()
        return hashlib.sha256(("scope-creep results " + key).encode()).hexdigest() if key else None

    def finish(self, path):
        """Send the audio, then the call. The call goes last because it cannot change afterwards."""
        data, audio = json.loads(path.read_text()), path.with_suffix(".wav")
        if audio.exists():
            name = f"/storage/v1/object/calls/{self.session()['user']}/{path.stem}.ogg"
            try:
                self.ask("POST", name, content=opus(audio), headers={"Content-Type": "audio/ogg"}, timeout=120)
            except TeamError as error:
                if "already exists" not in str(error):      # sent by an earlier try
                    raise
        if not self.ask("POST", "/rest/v1/rpc/finish_call", json={"call_id": path.stem, "call_data": data, "proof": self.proof()}).json():
            raise TeamError(f"{path.stem} was not started by {self.session()['email']}")
        path.with_suffix(".sent").touch()

    def upload_waiting(self):
        """This person's finished calls that are still only on this machine."""
        with SENDING:
            try:
                user = self.session()["user"]
            except (TeamError, httpx.HTTPError):
                return
            for path in sorted((PRIVATE / "calls").glob("*.json")):
                if path.with_suffix(".sent").exists():
                    continue
                try:
                    data = json.loads(path.read_text())
                    if data.get("complete") and data.get("tester_id") == user:
                        self.finish(path)
                        print(f"    uploaded: {path.stem}", flush=True)
                except (TeamError, httpx.HTTPError, ValueError, OSError) as error:
                    print(f"    not uploaded yet, will try again later: {path.stem}: {error}", flush=True)

    def calls(self, after=""):
        """Finished calls newer than a time, oldest first, a page at a time."""
        while True:
            page = self.ask("GET", "/rest/v1/calls", params={"select": "*", "order": "finished_at", "limit": 100,
                                                             "finished_at": "gt." + after if after else "not.is.null"}).json()
            yield from page
            if len(page) < 100:
                return
            after = page[-1]["finished_at"]

    def open_calls(self):
        """Calls that started and never reported back, or are being played now."""
        return self.ask("GET", "/rest/v1/calls", params={"select": "*", "data": "is.null"}).json()

    def balance(self, key):
        """The latest balance somebody entered for this Sarvam key, or None."""
        rows = self.ask("GET", "/rest/v1/balances", params={"select": "*", "key_id": "eq." + key, "order": "entered_at.desc", "limit": 1}).json()
        return rows[0] if rows else None

    def enter_balance(self, key, credits):
        self.ask("POST", "/rest/v1/balances", json={"key_id": key, "credits_rs": credits})

    def audio(self, user, id):
        return self.ask("GET", f"/storage/v1/object/authenticated/calls/{user}/{id}.ogg", timeout=120).content


def opus(path):
    """A saved WAV as Opus, about a tenth of the size."""
    import soundfile
    with wave.open(str(path)) as w:
        rate, samples = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), np.int16)
    out = io.BytesIO()
    with soundfile.SoundFile(out, "w", rate, 1, format="OGG", subtype="OPUS") as f:
        for i in range(0, len(samples), rate):      # one large write can overflow the encoder's stack
            f.write(samples[i:i + rate])
    return out.getvalue()
