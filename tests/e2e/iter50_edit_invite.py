"""Editing an invite: replies kept, same link, guests told of a new date, calendar + preview updated.
Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iter50_edit_invite.py
"""
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_inspiration_path import URL, clerk  # noqa: E402
from iter48_bring_reminder import call, db, step, fails  # noqa: E402

def jwt_for(email):
    uid = clerk("/users?email_address=" + urllib.parse.quote(email), None, "GET")[0]["id"]
    return clerk(f"/sessions/{clerk('/sessions', {'user_id': uid})['id']}/tokens", {"expires_in_seconds": 600})["jwt"]


H = {"Authorization": "Bearer " + jwt_for("asha+clerk_test@example.com")}
fields = {"title": "TEST_Edit", "when": "2027-04-10T20:00", "where": "TEST Old Hall", "area": "Indiranagar", "bring": ["ice", "chips"],
          "place": {"lat": 12.97, "lng": 77.64, "name": "TEST Old Hall"}}
body = {"template_id": "hp-megaphone-collage", "fields": fields}
s, inv = call("POST", "/invites", body, H)
iid = inv["id"]
s, a = call("POST", f"/invites/{iid}/rsvp", {"name": "TEST_A", "answer": "in", "claim": "ice"})
s, b = call("POST", f"/invites/{iid}/rsvp", {"name": "TEST_B", "answer": "maybe"})
call("PUT", f"/invites/{iid}/reminder", {"email": "delivered@resend.dev", "tz": "UTC"}, {"X-Guest-Token": a["guest_token"]})
ua = {"User-Agent": "WhatsApp/2.24"}
req = urllib.request.Request(f"{URL}/api/s/{iid}", headers=ua)
before = urllib.request.urlopen(req).read().decode()
before_img = before.split('og:image" content="')[1].split('"')[0]

s, r = call("PUT", f"/invites/{iid}", {**body, "fields": {**fields, "when": "2027-04-11T19:30"}}, H)
step("edit_ok_moved", s == 200 and r["moved"] is True and r["id"] == iid, r)
doc = db.invites.find_one({"id": iid})
step("date_saved", doc["fields"]["when"] == "2027-04-11T19:30" and doc["edit_seq"] == 1)
step("replies_kept", db.rsvps.count_documents({"invite_id": iid}) == 2)
step("claim_kept", db.rsvps.find_one({"invite_id": iid, "name": "TEST_A"})["claim"] == "ice")
s, g = call("GET", f"/invites/{iid}", None, {"X-Guest-Token": a["guest_token"]})
step("guest_sees_new_date", s == 200 and g["when"] == "2027-04-11T19:30" and g["edit_seq"] == 1 and g["me"]["name"] == "TEST_A")
after = urllib.request.urlopen(urllib.request.Request(f"{URL}/api/s/{iid}", headers=ua)).read().decode()
after_img = after.split('og:image" content="')[1].split('"')[0]
step("new_preview_name", after_img != before_img and "Sun 11 Apr" in after, f"{before_img[-20:]} -> {after_img[-20:]}")
step("preview_image_loads", urllib.request.urlopen(urllib.request.Request(after_img, headers=ua)).status == 200)
time.sleep(5)
stop = db.rsvps.find_one({"invite_id": iid, "name": "TEST_A"})["reminder_stop"]
ics = urllib.request.urlopen(urllib.request.Request(f"{URL}/api/reminders/calendar/{stop}.ics", headers=ua)).read().decode()
step("calendar_updated", "DTSTART:20270411T193000" in ics and "SEQUENCE:1" in ics and f"UID:{iid}@knockknock" in ics and "TEST Old Hall" in ics)
s, r = call("PUT", f"/invites/{iid}", {**body, "fields": {**fields, "when": "2027-04-11T19:30", "line": "new line"}}, H)
step("text_edit_not_moved", s == 200 and r["moved"] is False, r)
s, r = call("PUT", f"/invites/{iid}", {**body, "fields": {**fields, "when": "2027-04-11T19:30", "bring": ["chips", "cups"]}}, H)
step("removed_item_releases_claim", db.rsvps.find_one({"invite_id": iid, "name": "TEST_A"})["claim"] is None)
s, r = call("PUT", f"/invites/{iid}", {**body, "fields": {**fields}}, {"Authorization": "Bearer " + jwt_for("ravi+clerk_test@example.com")})
step("other_host_refused", s == 404, s)
s, r = call("PUT", f"/invites/{iid}", {"template_id": "bd-ruby-disco", "fields": fields}, H)
step("other_occasion_refused", s == 400, s)
print("invite", iid, "fails", fails)
