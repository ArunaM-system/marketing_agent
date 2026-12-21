"""One recipient per handoff. The server never sends, schedules or purchases."""

from datetime import date
from hashlib import sha256
import re
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import Field, field_validator, model_validator

from .models import Model, Short, Version, web_url
from .store import change, database, load, now, workspace_id

router = APIRouter(prefix="/api")
EMAIL = re.compile(r"[a-zA-Z0-9_+.%-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,63}")
PHONE = re.compile(r"\+[1-9][0-9]{7,14}")


def normalize(value):
    value = value.lower().strip()
    if not EMAIL.fullmatch(value) and not PHONE.fullmatch(value):
        raise ValueError("Enter an email or international phone number such as +919876543210.")
    return value


class Suppression(Model):
    address: Short
    _valid = field_validator("address")(normalize)


class Recipient(Version):
    channel: Literal["Email", "WhatsApp"]
    name: Short
    town: str = Field(default="", max_length=100)
    address: Short
    source: Short
    proof: Short
    consent_date: date
    verified: Literal[True]
    consent: Literal[True]
    _valid = field_validator("address")(normalize)
    _source = field_validator("source")(web_url)

    @model_validator(mode="after")
    def validate_address(self):
        if (self.channel == "Email") != bool(EMAIL.fullmatch(self.address)):
            raise ValueError("Destination does not match the selected channel.")
        if self.consent_date > date.today():
            raise ValueError("Consent date cannot be in the future.")
        return self


class Handoff(Version):
    recipient: Short
    sender: Short
    postal: Short


class Confirm(Handoff):
    digest: Short
    approved: Literal[True]


def blocked(db, address):
    if db.execute("SELECT 1 FROM optouts WHERE workspace_id=? AND address=?", (workspace_id(), address)).fetchone():
        raise HTTPException(409, "This destination has opted out. Handoff blocked.")


@router.get("/optouts")
def optouts():
    with database() as db:
        return [
            {"address": a, "created": t}
            for a, t in db.execute("SELECT address,created FROM optouts WHERE workspace_id=? ORDER BY created DESC", (workspace_id(),))
        ]


@router.post("/optouts")
def optout(data: Suppression):
    with database() as db:
        db.execute("INSERT OR IGNORE INTO optouts(address,created,workspace_id) VALUES (?,?,?)", (data.address, now(), workspace_id()))
    return {"blocked": True}


@router.post("/runs/{key}/recipients")
def add_recipient(key: str, data: Recipient):
    with change(key, data.version) as (db, run):
        if run["mode"] == "sample" or data.channel not in run["reviews"]:
            raise HTTPException(409, "Choose a selected messaging channel in a real campaign.")
        blocked(db, data.address)
        if any(r["address"] == data.address for r in run["recipients"]):
            raise HTTPException(409, "This recipient is already on file.")
        item = data.model_dump(mode="json", exclude={"version"})
        run["recipients"].append(dict(item, id=uuid4().hex, created=now()))
        run["events"].append(
            dict(time=now(), action="User attestation recorded (not independently verified)", item=data.channel)
        )
    return run


def make_preview(db, run, data):
    if run["mode"] == "sample" or run["version"] != data.version:
        raise HTTPException(409, "Use a current, non-sample report.")
    person = next((r for r in run["recipients"] if r["id"] == data.recipient), None)
    if not person or not person["consent"] or not person["verified"]:
        raise HTTPException(409, "A recipient with user-recorded consent and identity attestations is required.")
    blocked(db, person["address"])
    channel = person["channel"]
    if any(run["reviews"][key]["decision"] != "approved" for key in ["plan", channel]):
        raise HTTPException(409, "Approve the plan and this draft first.")
    body = next(d["body"] for d in run["report"]["drafts"] if d["channel"] == channel)
    for key, value in {
        "first_name": person["name"].split()[0],
        "town": person["town"],
        "sender_name": data.sender,
    }.items():
        if value:
            body = body.replace("{{" + key + "}}", value)
    if "{{" in body or "}}" in body:
        raise HTTPException(422, "Unresolved placeholder. Check the town or edit the template.")
    company = run["brief"]["company"]
    if channel == "Email":
        if not re.match(r"(?i)^Subject: [^\r\n]+\r?\n\r?\n.+", body):
            raise HTTPException(422, "Email needs a Subject line, blank line and body.")
        footer = "Marketing email. Reply UNSUBSCRIBE to stop receiving these emails."
    else:
        footer = "Marketing message. Reply STOP to opt out."
    body += f"\n\n{data.sender} · {company}\n{data.postal}\n{footer}"
    digest = sha256((person["address"] + "\n" + body).encode()).hexdigest()
    return {"body": body, "address": person["address"], "digest": digest, "channel": channel}


@router.post("/runs/{key}/preview")
def preview(key: str, data: Handoff):
    with database() as db:
        return make_preview(db, load(db, key), data)


@router.post("/runs/{key}/handoff")
def handoff(key: str, data: Confirm):
    with change(key, data.version) as (db, run):
        message = make_preview(db, run, data)
        if data.digest != message["digest"]:
            raise HTTPException(409, "Preview changed. Review this message again.")
        run["events"].append(
            dict(
                time=now(),
                item=message["channel"],
                reviewer=data.sender,
                action="Approved manual handoff",
                recipient=data.recipient,
                digest=data.digest,
            )
        )
    return {"message": message, "run": run}
