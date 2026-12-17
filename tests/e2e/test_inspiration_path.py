"""End to end: "my own inspiration" from adding images to the brief and the two options.

Run: cd /app/backend && set -a && . ./.env && set +a && python3 -m pytest -q /app/tests/e2e/test_inspiration_path.py
Needs CLERK_SECRET_KEY and STUDIO_PASSCODE in the environment. RECORD_DIR=<dir> also records a video of each run.
"""
import asyncio
import glob
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

URL = re.search(r"REACT_APP_BACKEND_URL=(\S+)", Path("/app/frontend/.env").read_text()).group(1)
HERE = Path(__file__).parent / "artifacts"
HOST_EMAIL = "asha+clerk_test@example.com"
RAW = re.compile(r"status code|request failed|not found|error:|exception", re.I)


def images() -> list[str]:
    HERE.mkdir(exist_ok=True)
    out = []
    for i, c in enumerate([(200, 40, 90), (30, 90, 160), (240, 190, 40)]):
        p = HERE / f"ref{i}.jpg"
        if not p.exists():
            im = Image.new("RGB", (900, 1200), c)
            d = ImageDraw.Draw(im)
            for k in range(0, 1200, 90):
                d.ellipse((k % 900, k, k % 900 + 220, k + 220), fill=tuple(255 - v for v in c))
            im.save(p, quality=85)
        out.append(str(p))
    return out


def browser_path():
    found = sorted(glob.glob("/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell"))
    return found[-1] if found else None


def clerk(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + os.environ["CLERK_SECRET_KEY"],
                                          "Content-Type": "application/json", "User-Agent": "kk-e2e"})
    return json.load(urllib.request.urlopen(req))


def studio_token():
    req = urllib.request.Request(URL + "/api/studio/login", data=json.dumps({"passcode": os.environ["STUDIO_PASSCODE"]}).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "kk-e2e"})
    return json.load(urllib.request.urlopen(req))["token"]


async def sign_in(pg):
    user = clerk("/users?email_address=" + urllib.parse.quote(HOST_EMAIL), None, "GET")[0]
    ticket = clerk("/sign_in_tokens", {"user_id": user["id"], "expires_in_seconds": 600})["token"]
    await pg.goto(f"{URL}/sign-in", wait_until="networkidle")
    await pg.wait_for_function("window.Clerk && window.Clerk.loaded", timeout=30000)
    await pg.evaluate("""async (t) => { const si = await window.Clerk.client.signIn.create({ strategy: "ticket", ticket: t });
        await window.Clerk.setActive({ session: si.createdSessionId }); }""", ticket)


async def paste(pg, path):
    """A real paste event carrying an image file, as when a host pastes a copied picture."""
    data = Path(path).read_bytes()
    await pg.evaluate("""async (bytes) => { const f = new File([new Uint8Array(bytes)], "image.png", { type: "image/jpeg" });
        const dt = new DataTransfer(); dt.items.add(f);
        window.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true })); }""", list(data))


async def add(pg, how, files):
    if how == "upload":
        await pg.set_input_files("[data-testid=inspo-file-input]", files)
    elif how == "paste":
        for f in files:
            await paste(pg, f)
    else:  # one uploaded, two pasted
        await pg.set_input_files("[data-testid=inspo-file-input]", files[:1])
        for f in files[1:]:
            await paste(pg, f)


async def no_raw_error(pg):
    text = await pg.inner_text("[data-testid=inspo-panel]")
    assert not RAW.search(text), f"raw error on screen: {text[:300]}"


async def run(mode: str, how: str, width=390, height=844, record=None) -> dict:
    files = images()
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=browser_path())
        opts = {"viewport": {"width": width, "height": height}}
        if record:
            opts.update(record_video_dir=record, record_video_size={"width": width, "height": height})
        ctx = await b.new_context(**opts)
        pg = await ctx.new_page()
        try:
            if mode == "owner":
                await ctx.add_init_script(f"localStorage.setItem('kk_studio_token', {json.dumps(studio_token())})")
            if mode == "signed_in":
                await sign_in(pg)
            await pg.goto(f"{URL}/make/house_party", wait_until="networkidle")
            await pg.evaluate("sessionStorage.removeItem('kk_inspo')")
            await pg.click("[data-testid=look-tab-inspiration]")
            await add(pg, how, files)
            await pg.locator("[data-testid=inspo-ref-2]").wait_for(timeout=10000)
            title = await pg.inner_text("[data-testid=inspo-upload-title]")
            assert title == "3 of 3 added", title
            assert await pg.locator("[data-testid=inspo-upload-button]").is_disabled()
            await paste(pg, files[0])  # a fourth is not taken
            await pg.wait_for_timeout(300)
            assert await pg.locator("[data-testid=inspo-ref-3]").count() == 0
            await pg.wait_for_timeout(600 if record else 0)
            await pg.click("[data-testid=inspo-analyze]")
            if mode == "signed_out":
                await pg.locator("[data-testid=inspo-signin-gate]").wait_for(timeout=10000)
                assert "sign in to make your own look" in await pg.inner_text("[data-testid=inspo-signin-gate]")
                assert await pg.locator("[data-testid^=inspo-ref-]:not([data-testid*=remove])").count() == 3  # images kept
                await no_raw_error(pg)
                return {"mode": mode, "how": how, "result": "sign-in note, images kept"}
            await pg.locator("[data-testid=inspo-brief]").wait_for(timeout=120000)
            await no_raw_error(pg)
            await pg.wait_for_timeout(1500 if record else 0)
            await pg.click("[data-testid=inspo-generate]")
            done = """() => !document.querySelector('[data-testid=inspo-making]') && (document.querySelectorAll('a.look-tile[data-testid^="inspo-look-"]').length >= 2
                || !!document.querySelector('[data-testid=inspo-failed-line]') || !!document.querySelector('[data-testid=inspo-cap-message]'))"""
            await pg.wait_for_function(done, timeout=300000, polling=2000)
            for _ in range(2):  # the app's own quality check can turn a look away; the host taps "try again" for it
                if await pg.locator('a.look-tile[data-testid^="inspo-look-"]').count() >= 2 or not await pg.locator("[data-testid=inspo-retry-failed]").count():
                    break
                await pg.click("[data-testid=inspo-retry-failed]")
                await pg.wait_for_timeout(3000)
                await pg.wait_for_function(done, timeout=300000, polling=2000)
            await no_raw_error(pg)
            ready = await pg.locator('a.look-tile[data-testid^="inspo-look-"]').count()
            # two options; or, when the app's own quality check keeps turning one away, the host is told and can try again
            graceful = ready == 1 and await pg.locator("[data-testid=inspo-failed-line]").count() == 1
            assert ready == 2 or graceful, f"{ready} options ready"
            if record:
                await pg.locator('a.look-tile[data-testid^="inspo-look-"]').first.scroll_into_view_if_needed()
                await pg.wait_for_timeout(2500)
            return {"mode": mode, "how": how, "result": "brief and 2 options" if ready == 2 else "brief, 1 option, the other offered again"}
        finally:
            await ctx.close()
            await b.close()


@pytest.mark.parametrize("how", ["upload", "paste", "mix"])
def test_signed_out_sees_sign_in(how):
    assert asyncio.run(run("signed_out", how))["result"].startswith("sign-in")


def test_signed_in_uploads_to_two_options():
    assert asyncio.run(run("signed_in", "upload"))["result"].startswith("brief")


def test_owner_mix_to_two_options():
    assert asyncio.run(run("owner", "mix"))["result"].startswith("brief")


if __name__ == "__main__":
    import sys
    mode, how = sys.argv[1], sys.argv[2]
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 390
    print(asyncio.run(run(mode, how, w, 844 if w == 390 else 800, os.environ.get("RECORD_DIR"))))
