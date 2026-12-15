"""Studio lockout test (run LAST): 5 wrong passcodes -> 429; also probes X-Forwarded-For spoofing."""
import os
import uuid

import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
URL = f"{BASE_URL}/api/studio/login"


def test_lockout_after_5_wrong():
    codes = []
    for _ in range(5):
        r = requests.post(URL, json={"passcode": "TEST_wrong"}, timeout=30)
        codes.append((r.status_code, r.json()["detail"]))
    print(codes)
    assert [c for c, _ in codes[:4]] == [401] * 4
    assert codes[4][0] == 429 and "Too many wrong tries" in codes[4][1]
    # even the correct passcode is refused while locked
    r = requests.post(URL, json={"passcode": "studio-1012027"}, timeout=30)
    assert r.status_code == 429


def test_lockout_not_bypassable_with_spoofed_xff():
    spoof = f"10.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}.7"
    r = requests.post(URL, json={"passcode": "studio-1012027"}, headers={"X-Forwarded-For": spoof}, timeout=30)
    print("spoofed XFF", spoof, r.status_code, r.text[:80])
    assert r.status_code == 429, "lockout bypassed by sending a fake X-Forwarded-For header"
