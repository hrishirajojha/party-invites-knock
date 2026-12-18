"""Bring reminders: set/cancel email, cron auth, day-before send once, stop link.
Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter48_bring_reminder.py
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, clerk  # noqa: E402

db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
fails = []


def call(method, path, body=None, headers=None):
    req = urllib.request.Request(f"{URL}/api{path}", data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"Content-Type": "application/json", "User-Agent": "kk-e2e", **(headers or {})})
    try:
        r = urllib.request.urlopen(req, timeout=60)
        return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:200]


def step(name, ok, info=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {info}")
    ok or fails.append(name)


uid = clerk("/users?email_address=" + urllib.parse.quote("asha+clerk_test@example.com"), None, "GET")[0]["id"]
jwt = clerk(f"/sessions/{clerk('/sessions', {'user_id': uid})['id']}/tokens", {"expires_in_seconds": 600})["jwt"]
when = (datetime.now(timezone.utc) + timedelta(hours=20)).strftime("%Y-%m-%dT%H:%M")
s, inv = call("POST", "/invites", {"template_id": "hp-megaphone-collage", "fields": {"title": "TEST_Reminder", "when": when, "where": "TEST 9 Lane", "bring": ["ice", "chips"]}},
              {"Authorization": "Bearer " + jwt})
iid = inv["id"]
s, r = call("POST", f"/invites/{iid}/rsvp", {"name": "TEST_Guest", "answer": "in", "claim": "ice"})
tok = r["guest_token"]
G = {"X-Guest-Token": tok}
s, r = call("PUT", f"/invites/{iid}/reminder", {"email": "not-an-email", "tz": "UTC"}, G)
step("bad_email_rejected", s == 422, s)
s, r = call("PUT", f"/invites/{iid}/reminder", {"email": "delivered@resend.dev", "tz": "UTC"}, G)
step("set_reminder", s == 200 and r["reminder_email"] == "delivered@resend.dev", r)
s, r = call("GET", f"/invites/{iid}", None, G)
step("me_shows_email", r["me"]["reminder_email"] == "delivered@resend.dev")
s, r = call("PUT", f"/invites/{iid}/reminder", {"email": "x@example.com"}, {"X-Guest-Token": "nope"})
step("other_token_refused", s == 404, s)
s, _ = call("POST", "/cron/reminders", {"run_id": "t"})
step("cron_401_without_auth", s == 401, s)
A = {"Authorization": "Bearer " + os.environ["WEBHOOK_CRON_SECRET"]}
s, r = call("POST", "/cron/reminders", {"run_id": f"t-{time.time()}"}, A)
step("cron_ack", s == 200, r)
time.sleep(6)
doc = db.rsvps.find_one({"invite_id": iid})
step("sent_once_key_set", doc.get("reminder_sent_key") == f"{when}|ice", doc.get("reminder_sent_key"))
call("POST", "/cron/reminders", {"run_id": f"t2-{time.time()}"}, A)
time.sleep(4)
step("not_resent", db.rsvps.find_one({"invite_id": iid}).get("reminder_sent_key") == f"{when}|ice")
rid = f"dup-{time.time()}"
call("POST", "/cron/reminders", {"run_id": rid}, A)
s, r = call("POST", "/cron/reminders", {"run_id": rid}, A)
step("duplicate_run_acked", s == 200 and r.get("duplicate"), r)
req = urllib.request.urlopen(urllib.request.Request(f"{URL}/api/reminders/stop/{doc['reminder_stop']}", headers={"User-Agent": "kk-e2e"}))
step("stop_link", req.status == 200 and db.rsvps.find_one({"invite_id": iid}).get("reminder_email") is None)
s, r = call("POST", f"/invites/{iid}/rsvp", {"name": "TEST_Guest", "answer": "in", "claim": None}, G)
time.sleep(21)
s, r = call("PUT", f"/invites/{iid}/reminder", {"email": "delivered@resend.dev"}, G)
step("needs_claim", s == 400, s)
print("invite", iid, "fails", fails)
