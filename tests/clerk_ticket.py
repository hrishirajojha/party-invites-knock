# Mint a Clerk sign-in ticket for a test host (email arg) and write it to /tmp/ticket.txt. Never prints the key.
import os, sys, json, urllib.request, urllib.parse

def _dev_secret(name="CLERK_SECRET_KEY"):
    if os.environ.get(name): return os.environ[name]
    for line in open("/app/backend/.env"):
        if line.startswith(name + "="): return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("no key")

SK = _dev_secret()
H = {"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "emergent-test"}

def call(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers=H)
    return json.load(urllib.request.urlopen(req))

email = sys.argv[1]
users = call("/users?" + urllib.parse.urlencode({"email_address": email}), method="GET")
uid = users[0]["id"]
t = call("/sign_in_tokens", {"user_id": uid, "expires_in_seconds": 900})["token"]
open("/tmp/ticket.txt", "w").write(t)
print("ticket ok for", uid)
