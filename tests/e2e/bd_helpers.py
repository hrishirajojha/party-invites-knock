"""Shared helpers for the birthday checks (studio token, Clerk session token, simple API calls)."""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

URL = re.search(r"REACT_APP_BACKEND_URL=(\S+)", Path("/app/frontend/.env").read_text()).group(1).rstrip("/")
HOST_EMAIL = "asha+clerk_test@example.com"
CAKE = "open-birthday-cake-48d5611b"
LOOK = "bd-candle-glow"


def _env(name):
    if os.environ.get(name):
        return os.environ[name]
    for line in open("/app/backend/.env"):
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit(name + " missing")


def clerk(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + _env("CLERK_SECRET_KEY"),
                                          "Content-Type": "application/json", "User-Agent": "kk-e2e"})
    return json.load(urllib.request.urlopen(req))


def host_user():
    return clerk("/users?email_address=" + urllib.parse.quote(HOST_EMAIL), None, "GET")[0]


def host_token():
    s = clerk("/sessions", {"user_id": host_user()["id"]})
    return clerk(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 900})["jwt"]


def api(method, path, body=None, headers=None, timeout=60):
    h = {"Content-Type": "application/json", "User-Agent": "kk-e2e", **(headers or {})}
    req = urllib.request.Request(URL + path, method=method, headers=h,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:  # noqa: BLE001
            return e.code, raw


def studio_token():
    return api("POST", "/api/studio/login", {"passcode": _env("STUDIO_PASSCODE")})[1]["token"]


def set_approved(tid, value, tok=None):
    return api("PATCH", f"/api/studio/templates/{tid}", {"approved": value}, {"X-Studio-Token": tok or studio_token()})
