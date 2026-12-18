import logging
import os
import secrets
from maps import place_line
from datetime import datetime, timedelta, timezone
from html import escape

import requests
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from starlette.concurrency import run_in_threadpool

from clerk_auth import CLERK_BACKEND_API, require_user
from emailer import app_url, send_email

logger = logging.getLogger(__name__)
NOTIFY_GAP = timedelta(hours=24)


def optional_user(request: Request) -> dict | None:
    """The signed-in host if a session is sent, else None (old private links still work without one)."""
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer ") and not request.cookies.get("__session"):
        return None
    try:
        return require_user(request)
    except HTTPException:
        return None


def _clerk_profile(user_id: str) -> dict:
    res = requests.get(f"{CLERK_BACKEND_API}/users/{user_id}", timeout=10,
                       headers={"Authorization": f"Bearer {os.environ['CLERK_SECRET_KEY']}", "User-Agent": "knock-knock"})
    res.raise_for_status()
    u = res.json()
    primary = next((e["email_address"] for e in u.get("email_addresses", []) if e["id"] == u.get("primary_email_address_id")), "")
    name = " ".join(x for x in (u.get("first_name"), u.get("last_name")) if x) or primary.split("@")[0]
    return {"name": name[:60], "email": primary}


async def ensure_host(db, user_id: str) -> dict:
    """Only the host's name and email are kept, plus their email on/off switch."""
    doc = await db.hosts.find_one({"user_id": user_id}, {"_id": 0})
    if doc and doc.get("email"):
        return doc
    try:
        prof = await run_in_threadpool(_clerk_profile, user_id)
    except requests.RequestException:
        raise HTTPException(502, "Couldn't read your account. Try again.")
    await db.hosts.update_one({"user_id": user_id}, {"$set": prof, "$setOnInsert": {
        "notify": True, "unsub_token": secrets.token_urlsafe(24), "created_at": datetime.now(timezone.utc).isoformat()}}, upsert=True)
    return await db.hosts.find_one({"user_id": user_id}, {"_id": 0})


def _reply_email(title: str, n: int, party_url: str, unsub_url: str, where: str = "") -> tuple[str, str]:
    subject = f"{n} new {'reply' if n == 1 else 'replies'} for {title}"
    html = (
        '<table role="presentation" width="100%" style="background:#F4EFE4"><tr><td style="padding:32px 24px;font-family:Arial,sans-serif;color:#15130F">'
        f'<p style="font-size:13px;letter-spacing:1px;text-transform:uppercase;margin:0 0 12px">knock knock</p>'
        f'<h1 style="font-size:26px;margin:0 0 16px">{escape(subject)}</h1>'
        + (f'<p style="font-size:14px;margin:0 0 12px">{escape(where)}</p>' if where else "")
        + '<p style="font-size:15px;line-height:1.5;margin:0 0 24px">See who is coming, their plus-ones and who is bringing what.</p>'
        f'<a href="{escape(party_url)}" style="display:inline-block;background:#1F3FD6;color:#F4EFE4;padding:14px 24px;border-radius:999px;text-decoration:none;font-size:15px">see your guest list</a>'
        '<p style="font-size:12px;color:#5c574c;margin:32px 0 0">You get at most one of these a day per invite. Sent by knock knock. '
        f'<a href="{escape(unsub_url)}" style="color:#5c574c">Stop these emails</a></p>'
        '</td></tr></table>')
    return subject, html


async def notify_host(db, invite_id: str) -> None:
    """After a reply: email the host unless they already had one for this party in the last 24 hours."""
    try:
        inv = await db.invites.find_one({"id": invite_id}, {"_id": 0, "owner_id": 1, "fields.title": 1, "fields.where": 1, "fields.area": 1, "last_notified_at": 1, "created_at": 1})
        if not inv or not inv.get("owner_id"):
            return
        host = await db.hosts.find_one({"user_id": inv["owner_id"]}, {"_id": 0})
        if not host or not host.get("notify") or not host.get("email"):
            return
        now = datetime.now(timezone.utc)
        since = inv.get("last_notified_at") or inv["created_at"]
        took = await db.invites.update_one(
            {"id": invite_id, "$or": [{"last_notified_at": None}, {"last_notified_at": {"$lte": (now - NOTIFY_GAP).isoformat()}}]},
            {"$set": {"last_notified_at": now.isoformat()}})
        if not took.modified_count:
            return
        n = await db.rsvps.count_documents({"invite_id": invite_id, "updated_at": {"$gt": since}})
        if not n:
            return
        f = inv["fields"]
        base = app_url()
        subject, html = _reply_email(f["title"], n, f"{base}/parties/{invite_id}", f"{base}/api/unsubscribe/{host['unsub_token']}",
                                     place_line(f.get("where") or "", f.get("area") or "") if f.get("where") else "")
        try:
            await send_email(to=[host["email"]], subject=subject, html=html, idempotency_key=f"replies-{invite_id}-{now:%Y%m%d%H}")
        except Exception:
            # give the slot back so the next reply tries again
            await db.invites.update_one({"id": invite_id, "last_notified_at": now.isoformat()}, {"$set": {"last_notified_at": inv.get("last_notified_at")}})
            raise
    except Exception:  # a failed email never affects the guest's reply
        logger.exception("reply email failed for %s", invite_id)


def create_host_router(db) -> APIRouter:
    r = APIRouter(prefix="/api")

    @r.post("/me")
    async def me(user: dict = Depends(require_user)):
        h = await ensure_host(db, user["user_id"])
        return {"name": h["name"], "email": h["email"], "notify": h.get("notify", True)}

    @r.get("/my/parties")
    async def my_parties(user: dict = Depends(require_user)):
        invs = await db.invites.find({"owner_id": user["user_id"]}, {"_id": 0, "id": 1, "occasion": 1, "template_id": 1, "edit_seq": 1, "fields.title": 1, "fields.when": 1, "created_at": 1}) \
            .sort("created_at", -1).to_list(500)
        ids = [i["id"] for i in invs]
        tally = {i: {"in": 0, "maybe": 0, "out": 0} for i in ids}
        async for row in db.rsvps.aggregate([{"$match": {"invite_id": {"$in": ids}}},
                                             {"$group": {"_id": {"i": "$invite_id", "a": "$answer"}, "n": {"$sum": 1}}}]):
            tally[row["_id"]["i"]][row["_id"]["a"]] = row["n"]
        return [{"id": i["id"], "title": i["fields"]["title"], "when": i["fields"]["when"], "created_at": i["created_at"],
                 "thumb": f"/api/s/{i['id']}/preview.jpg?e={i.get('edit_seq', 0)}", "counts": tally[i["id"]], "occasion": i.get("occasion"),
                 "template_id": i.get("template_id")} for i in invs]

    @r.post("/my/claim/{invite_id}")
    async def claim(invite_id: str, x_manage_token: str = Header(default=""), user: dict = Depends(require_user)):
        from invites import sha  # same hash the private links use
        doc = await db.invites.find_one({"id": invite_id}, {"_id": 0, "manage_token_hash": 1, "owner_id": 1})
        if not doc or not x_manage_token or not secrets.compare_digest(doc["manage_token_hash"], sha(x_manage_token)):
            raise HTTPException(404, "Invite not found")
        if doc.get("owner_id") not in (None, user["user_id"]):
            raise HTTPException(409, "This invite is already on another account")
        await ensure_host(db, user["user_id"])
        await db.invites.update_one({"id": invite_id}, {"$set": {"owner_id": user["user_id"]}})
        return {"ok": True}

    @r.get("/unsubscribe/{token}", response_class=HTMLResponse)
    async def unsubscribe(token: str):
        res = await db.hosts.update_one({"unsub_token": token}, {"$set": {"notify": False}})
        msg = "Done. You won't get reply emails any more." if res.matched_count else "That link didn't work."
        return (f'<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>knock knock</title>'
                f'<body style="background:#F4EFE4;color:#15130F;font-family:Arial,sans-serif;padding:48px 24px">'
                f'<p style="letter-spacing:1px;text-transform:uppercase;font-size:13px">knock knock</p><h1 style="font-size:24px">{escape(msg)}</h1></body>')

    return r
