# Mints a Clerk sign-in ticket and a session JWT for Host A (test host), writes them to /tmp/clerk_a.json
import os, json, urllib.request, urllib.parse


def _dev_secret(name="CLERK_SECRET_KEY"):
    if os.environ.get(name):
        return os.environ[name]
    for line in open("/app/backend/.env"):
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit(name + " missing")


SK = _dev_secret()


def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json",
                                                         "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))


if __name__ == "__main__":
    users = bapi("/users?" + urllib.parse.urlencode({"email_address": "asha+clerk_test@example.com"}), method="GET")
    uid = users[0]["id"]
    ticket = bapi("/sign_in_tokens", {"user_id": uid, "expires_in_seconds": 1200})["token"]
    sess = bapi("/sessions", {"user_id": uid})
    jwt = bapi(f"/sessions/{sess['id']}/tokens", {"expires_in_seconds": 1200})["jwt"]
    json.dump({"uid": uid, "ticket": ticket, "jwt": jwt}, open("/tmp/clerk_a.json", "w"))
    print("ok", uid)
