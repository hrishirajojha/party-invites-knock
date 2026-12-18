"""Toggle the two temporary approvals. Usage: python3 bd_toggle.py look_on | cake_on | revert | check_occasion_closed"""
import sys
sys.path.insert(0, "/app/tests/e2e")
from bd_helpers import CAKE, LOOK, api, host_token, set_approved, studio_token  # noqa: E402

cmd = sys.argv[1]
tok = studio_token()
if cmd == "look_on":
    s, d = set_approved(LOOK, True, tok); print("look", s, d.get("approved") if isinstance(d, dict) else d)
elif cmd == "cake_on":
    s, d = set_approved(CAKE, True, tok); print("cake", s, d.get("approved") if isinstance(d, dict) else d)
elif cmd == "check_occasion_closed":
    s, b = api("POST", "/api/invites", {"template_id": LOOK, "fields": {"title": "TEST_Riya", "when": "2027-03-06T20:00",
               "where": "x", "turning": 25}}, {"Authorization": "Bearer " + host_token()})
    print("look approved, cake not:", s, b)
elif cmd == "revert":
    for t in (CAKE, LOOK):
        s, d = set_approved(t, False, tok); print("revert", t, s, d.get("approved") if isinstance(d, dict) else d)
s, docs = api("GET", "/api/studio/templates", headers={"X-Studio-Token": tok})
print("now approved birthday:", [d["id"] for d in docs if d.get("occasion") == "birthday" and d.get("approved")])
