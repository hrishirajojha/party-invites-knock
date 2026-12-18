"""Day-before email reminders for guests who claimed something to bring (optional, guest-entered email)."""
import asyncio
import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from html import escape
from typing import Annotated, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, EmailStr, Field

from emailer import app_url, send_email
from maps import place_line
from invites import sha
from render import format_when

logger = logging.getLogger(__name__)
SEND_HOUR = 10  # local time, the day before
_tasks: set = set()


class ReminderIn(BaseModel):
    email: EmailStr = Field(max_length=200)
    tz: str = Field(default="UTC", max_length=60)


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def party_start(when: str, tz: str) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(when).replace(tzinfo=_zone(tz))
    except ValueError:
        return None


def send_time(start: datetime) -> datetime:
    return (start - timedelta(days=1)).replace(hour=SEND_HOUR, minute=0, second=0, microsecond=0)


def _email(title: str, when_label: str, where: str, item: str, invite_url: str, stop_url: str) -> tuple[str, str]:
    subject = f"Tomorrow: {title}. You're bringing {item}"
    html = (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F4EFE4;font-family:Georgia,serif;color:#1d1b17">'
        '<tr><td style="padding:32px 24px;max-width:520px">'
        f'<p style="font-size:13px;letter-spacing:.04em;margin:0 0 8px">a reminder for tomorrow</p>'
        f'<h1 style="font-size:26px;margin:0 0 16px">{escape(title)}</h1>'
        f'<p style="font-size:18px;margin:0 0 12px">You\'re bringing: <strong>{escape(item)}</strong></p>'
        f'<p style="font-size:15px;margin:0 0 6px">{escape(when_label)}</p>'
        + (f'<p style="font-size:15px;margin:0 0 24px">{escape(where)}</p>' if where else '<p style="margin:0 0 24px"></p>')
        + f'<a href="{escape(invite_url)}" style="display:inline-block;background:#1F3FD6;color:#F4EFE4;padding:14px 24px;border-radius:999px;text-decoration:none;font-size:15px">open the invite</a>'
        '<p style="font-size:12px;color:#5c574c;margin:32px 0 0">You asked for this one reminder when you replied. Sent by knock knock. '
        f'<a href="{escape(stop_url)}" style="color:#5c574c">Cancel this reminder</a></p>'
        '</td></tr></table>')
    return subject, html


def _ics_text(v: str) -> str:
    return v.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def party_ics(invite_id: str, f: dict, seq: int, claim: Optional[str], exact: bool) -> str:
    """The same calendar entry the invite page offers: same UID, a higher SEQUENCE after each edit, so calendars update it."""
    start = datetime.fromisoformat(f["when"])
    stamp = lambda d: d.strftime("%Y%m%dT%H%M%S")
    where = place_line(f.get("where") or "", f.get("area") or "") if exact else (f.get("area") or "")
    details = (f"You're bringing: {claim}\n" if claim else "") + f"{app_url()}/i/{invite_id}"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//knock knock//invite//EN", "METHOD:PUBLISH", "BEGIN:VEVENT", f"UID:{invite_id}@knockknock",
             f"SEQUENCE:{seq}", f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}", f"DTSTART:{stamp(start)}",
             f"DTEND:{stamp(start + timedelta(hours=3))}", f"SUMMARY:{_ics_text(f['title'])}", f"LOCATION:{_ics_text(where)}",
             f"DESCRIPTION:{_ics_text(details)}", "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_ics_text(details.split(chr(10))[0])}",
             "TRIGGER:-P1D", "END:VALARM", "END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(lines) + "\r\n"


def _change_email(title: str, when_label: str, where: str, item: Optional[str], invite_url: str, cal_url: Optional[str], stop_url: str) -> tuple[str, str]:
    subject = f"{title}: new date or place"
    html = (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F4EFE4;font-family:Georgia,serif;color:#1d1b17">'
        '<tr><td style="padding:32px 24px;max-width:520px">'
        '<p style="font-size:13px;letter-spacing:.04em;margin:0 0 8px">the host changed the plan</p>'
        f'<h1 style="font-size:26px;margin:0 0 16px">{escape(title)}</h1>'
        f'<p style="font-size:18px;margin:0 0 6px"><strong>{escape(when_label)}</strong></p>'
        + (f'<p style="font-size:15px;margin:0 0 12px">{escape(where)}</p>' if where else "")
        + (f'<p style="font-size:15px;margin:0 0 20px">You\'re still bringing: {escape(item)}</p>' if item else '<p style="margin:0 0 20px"></p>')
        + f'<a href="{escape(invite_url)}" style="display:inline-block;background:#1F3FD6;color:#F4EFE4;padding:14px 24px;border-radius:999px;text-decoration:none;font-size:15px">open the invite</a>'
        + (f' <a href="{escape(cal_url)}" style="display:inline-block;color:#1F3FD6;padding:14px 12px;font-size:15px">update my calendar</a>' if cal_url else "")
        + '<p style="font-size:12px;color:#5c574c;margin:32px 0 0">You gave this email when you replied. Sent by knock knock. '
        f'<a href="{escape(stop_url)}" style="color:#5c574c">Stop emails about this party</a></p>'
        '</td></tr></table>')
    return subject, html


async def _tell_one(db, doc: dict, invite_id: str, f: dict, seq: int) -> None:
    base, exact = app_url(), doc["answer"] == "in"
    subject, html = _change_email(f["title"], format_when(f["when"]), place_line(f.get("where") or "", f.get("area") or "") if exact else (f.get("area") or ""),
                                  doc.get("claim"), f"{base}/i/{invite_id}",
                                  f"{base}/api/reminders/calendar/{doc['reminder_stop']}.ics" if exact else None,
                                  f"{base}/api/reminders/stop/{doc['reminder_stop']}")
    await send_email(to=[doc["reminder_email"]], subject=subject, html=html, idempotency_key=f"moved-{doc['id']}-{seq}")
    await db.rsvps.update_one({"id": doc["id"], "moved_pending": seq}, {"$unset": {"moved_pending": ""}})


async def tell_guests_of_change(db, invite_id: str, seq: int) -> None:
    """One short email per edit that moves the date, time or place, to guests who said in or maybe and gave an email.
    Each is marked pending first, so a failed send is tried again by the half-hourly run."""
    inv = await db.invites.find_one({"id": invite_id}, {"_id": 0, "fields": 1})
    if not inv:
        return
    q = {"invite_id": invite_id, "answer": {"$in": ["in", "maybe"]}, "reminder_email": {"$nin": [None, ""]}}
    await db.rsvps.update_many(q, {"$set": {"moved_pending": seq}})
    async for doc in db.rsvps.find(q, {"_id": 0}):
        try:
            await _tell_one(db, doc, invite_id, inv["fields"], seq)
        except Exception:
            logger.exception("change email failed for %s (will retry)", doc["id"])


async def retry_change_emails(db) -> None:
    async for doc in db.rsvps.find({"moved_pending": {"$type": "int"}, "answer": {"$in": ["in", "maybe"]}, "reminder_email": {"$nin": [None, ""]}}, {"_id": 0}):
        inv = await db.invites.find_one({"id": doc["invite_id"]}, {"_id": 0, "fields": 1, "edit_seq": 1})
        if not inv:
            continue
        try:
            await _tell_one(db, doc, doc["invite_id"], inv["fields"], doc["moved_pending"])
        except Exception:
            logger.exception("change email retry failed for %s", doc["id"])


def create_reminder_router(db) -> APIRouter:
    r = APIRouter(prefix="/api")

    async def mine(invite_id: str, token: Optional[str]) -> dict:
        doc = await db.rsvps.find_one({"invite_id": invite_id, "guest_token_hash": sha(token)}, {"_id": 0}) if token else None
        if not doc:
            raise HTTPException(404, "Reply first, then ask for a reminder")
        return doc

    @r.put("/invites/{invite_id}/reminder")
    async def set_reminder(invite_id: str, body: ReminderIn, x_guest_token: Annotated[Optional[str], Header()] = None):
        doc = await mine(invite_id, x_guest_token)
        if doc.get("answer") != "in" or not doc.get("claim"):
            raise HTTPException(400, "Claim something to bring first")
        now = datetime.now(timezone.utc)
        last = doc.get("reminder_set_at")
        if last and doc.get("reminder_email") and datetime.fromisoformat(last) > now - timedelta(seconds=20):
            raise HTTPException(429, "Saved a moment ago. Try again in a few seconds.")
        await db.rsvps.update_one({"id": doc["id"]}, {"$set": {
            "reminder_email": str(body.email).lower(), "reminder_tz": _zone(body.tz).key,
            "reminder_stop": doc.get("reminder_stop") or secrets.token_urlsafe(24), "reminder_set_at": now.isoformat()}})
        return {"reminder_email": str(body.email).lower()}

    @r.delete("/invites/{invite_id}/reminder")
    async def clear_reminder(invite_id: str, x_guest_token: Annotated[Optional[str], Header()] = None):
        doc = await mine(invite_id, x_guest_token)
        await db.rsvps.update_one({"id": doc["id"]}, {"$set": {"reminder_email": None}})
        return {"reminder_email": None}

    @r.get("/reminders/stop/{token}", response_class=HTMLResponse)
    async def stop(token: str):
        await db.rsvps.update_one({"reminder_stop": token}, {"$set": {"reminder_email": None}})
        return HTMLResponse('<!doctype html><meta name="viewport" content="width=device-width"><body style="font-family:Georgia,serif;background:#F4EFE4;padding:40px">'
                            '<h1 style="font-size:24px">Reminder cancelled.</h1><p>You won\'t get an email about this party.</p></body>')

    @r.get("/reminders/calendar/{token}.ics")
    async def calendar(token: str):
        doc = await db.rsvps.find_one({"reminder_stop": token}, {"_id": 0})
        inv = await db.invites.find_one({"id": doc["invite_id"]}, {"_id": 0, "fields": 1, "edit_seq": 1}) if doc else None
        if not inv:
            raise HTTPException(404, "Not found")
        ics = party_ics(doc["invite_id"], inv["fields"], inv.get("edit_seq", 0), doc.get("claim") if doc["answer"] == "in" else None, doc["answer"] == "in")
        return Response(ics, media_type="text/calendar", headers={"Content-Disposition": 'attachment; filename="party.ics"'})

    async def send_due() -> int:
        now = datetime.now(timezone.utc)
        sent = 0
        async for doc in db.rsvps.find({"reminder_email": {"$nin": [None, ""]}, "answer": "in", "claim": {"$ne": None}}, {"_id": 0}):
            inv = await db.invites.find_one({"id": doc["invite_id"]}, {"_id": 0, "fields": 1, "tz": 1})
            if not inv:
                continue
            f = inv["fields"]
            start = party_start(f.get("when") or "", inv.get("tz") or doc.get("reminder_tz") or "UTC")
            key = f"{f.get('when')}|{doc['claim']}"
            if not start or doc.get("reminder_sent_key") == key or not (send_time(start) <= now < start):
                continue
            # take the slot first so overlapping runs never send twice
            took = await db.rsvps.update_one({"id": doc["id"], "reminder_sent_key": {"$ne": key}}, {"$set": {"reminder_sent_key": key}})
            if not took.modified_count:
                continue
            base = app_url()
            subject, html = _email(f["title"], format_when(f["when"]), place_line(f.get("where") or "", f.get("area") or ""), doc["claim"],
                                   f"{base}/i/{doc['invite_id']}", f"{base}/api/reminders/stop/{doc['reminder_stop']}")
            try:
                await send_email(to=[doc["reminder_email"]], subject=subject, html=html, idempotency_key=f"bring-{doc['id']}-{sha(key)[:16]}")
                sent += 1
            except Exception:
                logger.exception("bring reminder failed for %s", doc["id"])
                await db.rsvps.update_one({"id": doc["id"], "reminder_sent_key": key}, {"$set": {"reminder_sent_key": doc.get("reminder_sent_key")}})
        return sent

    @r.post("/cron/reminders")
    async def cron_reminders(request: Request, authorization: Annotated[Optional[str], Header()] = None):
        # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
        secret = os.environ.get("WEBHOOK_CRON_SECRET") or ""
        given = authorization[7:] if authorization and authorization.startswith("Bearer ") else ""
        if not secret or not hmac.compare_digest(given.encode(), secret.encode()):
            raise HTTPException(401, "Unauthorized")
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "Invalid body")
        run_id = request.headers.get("x-webhook-id") or (body or {}).get("run_id") or ""
        if run_id:
            seen = await db.cron_runs.update_one({"run_id": run_id}, {"$setOnInsert": {"run_id": run_id, "at": datetime.now(timezone.utc).isoformat()}}, upsert=True)
            if not seen.upserted_id:
                return {"ok": True, "duplicate": True}
        async def run():
            await retry_change_emails(db)
            await send_due()
        task = asyncio.create_task(run())
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
        return {"ok": True}

    return r
