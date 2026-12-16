# Testing: Emergent-managed Clerk (web)

Preview uses Clerk's development instance. Clerk bot protection blocks automated sign-up/password sign-in in headless browsers — expected, not a bug. Don't automate the form.

Backend signed-in calls: create a test user + session token with the dev secret (read CLERK_SECRET_KEY from env, falling back to /app/backend/.env inside the script; never print it or open .env with a view/cat tool). Always send a User-Agent to api.clerk.com, and a browser-like User-Agent to the preview URL (Cloudflare 1010 blocks Python's default).

```python
import os, json, urllib.request, urllib.parse
def _dev_secret(name="CLERK_SECRET_KEY"):
    if os.environ.get(name): return os.environ[name]
    for line in open("/app/backend/.env"):
        if line.startswith(name + "="): return line.split("=", 1)[1].strip().strip('"')
SK = _dev_secret()
def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None, method=method,
        headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))
# existing users: bapi("/users?email_address=" + urllib.parse.quote("asha+clerk_test@example.com"), None, "GET")[0]
user = bapi("/users", {"email_address": ["jane+clerk_test@example.com"], "first_name": "Jane"})
session = bapi("/sessions", {"user_id": user["id"]})
token = bapi(f"/sessions/{session['id']}/tokens", {"expires_in_seconds": 600})["jwt"]
```

UI signed in: create a sign-in ticket, open <preview_url>/sign-in, wait for window.Clerk?.loaded, then in page JS:
```js
const si = await window.Clerk.client.signIn.create({strategy: "ticket", ticket});
await window.Clerk.setActive({session: si.createdSessionId});
```
ticket = bapi("/sign_in_tokens", {"user_id": user["id"], "expires_in_seconds": 600})["token"]

`+clerk_test` emails always get code 424242. Verify: protected API 401 without token, 200 with; per-user isolation; signed-in UI renders; sign-out returns to signed-out UI.
