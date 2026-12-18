"""Party time zone from the map place drives the 10am day-before reminder; email links use APP_URL.
Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter49_party_tz.py
"""
import os
import sys
import time
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))
from iter48_bring_reminder import call, clerk, db, step, fails  # noqa: E402  (runs the iter48 checks first)

CITIES = [("Pacific/Auckland", -36.85, 174.76), ("Asia/Tokyo", 35.68, 139.69), ("Asia/Kolkata", 12.97, 77.59), ("Europe/London", 51.5, -0.12),
          ("America/New_York", 40.71, -74.0), ("America/Los_Angeles", 34.05, -118.24), ("Pacific/Honolulu", 21.3, -157.86)]
due = next(c for c in CITIES if datetime.now(ZoneInfo(c[0])).hour >= 11)
wait = next(c for c in CITIES if datetime.now(ZoneInfo(c[0])).hour < 9)
uid = clerk("/users?email_address=" + urllib.parse.quote("asha+clerk_test@example.com"), None, "GET")[0]["id"]
jwt = clerk(f"/sessions/{clerk('/sessions', {'user_id': uid})['id']}/tokens", {"expires_in_seconds": 600})["jwt"]
A = {"Authorization": "Bearer " + os.environ["WEBHOOK_CRON_SECRET"]}


def make(city):
    tz, lat, lng = city
    when = (datetime.now(ZoneInfo(tz)) + timedelta(days=1)).replace(hour=23, minute=0).strftime("%Y-%m-%dT%H:%M")
    s, inv = call("POST", "/invites", {"template_id": "hp-megaphone-collage", "fields": {"title": f"TEST_TZ {tz}", "when": when, "where": "TEST Hall",
                  "place": {"lat": lat, "lng": lng, "name": "TEST Hall"}, "bring": ["ice"]}}, {"Authorization": "Bearer " + jwt})
    iid = inv["id"]
    s, r = call("POST", f"/invites/{iid}/rsvp", {"name": "TEST_TZ", "answer": "in", "claim": "ice"})
    call("PUT", f"/invites/{iid}/reminder", {"email": "delivered@resend.dev", "tz": "UTC"}, {"X-Guest-Token": r["guest_token"]})
    step(f"tz_stored_{tz}", db.invites.find_one({"id": iid})["tz"] == tz, db.invites.find_one({"id": iid}).get("tz"))
    return iid, when


a, wa = make(due)
b, wb = make(wait)
call("POST", "/cron/reminders", {"run_id": f"tz-{time.time()}"}, A)
time.sleep(6)
step(f"due_sent_{due[0]}", db.rsvps.find_one({"invite_id": a}).get("reminder_sent_key") == f"{wa}|ice")
step(f"not_yet_{wait[0]}", not db.rsvps.find_one({"invite_id": b}).get("reminder_sent_key"))
step("no_reminder_base_stored", "reminder_base" not in db.rsvps.find_one({"invite_id": a}))
print("fails", fails)
