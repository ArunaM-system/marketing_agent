"""Local lead register and transparent qualification/scoring."""
import csv
import io
import json
import re
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import Field, field_validator

from .models import Model
from .store import database, now, workspace_id

router = APIRouter(prefix="/api/leads", tags=["leads"])


class LeadInput(Model):
    full_name: str = Field(default="", max_length=200)
    company: str = Field(min_length=1, max_length=200)
    designation: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=254)
    phone: str = Field(default="", max_length=40)
    website: str = Field(default="", max_length=500)
    industry: str = Field(default="", max_length=160)
    location: str = Field(default="", max_length=200)
    source: str = Field(default="Manual", max_length=200)
    campaign_id: str = Field(default="", max_length=64)
    status: Literal["New", "Contacted", "Qualified", "Disqualified", "Converted"] = "New"
    priority: Literal["Low", "Medium", "High"] = "Medium"
    notes: str = Field(default="", max_length=3000)
    evidence: list[str] = Field(default_factory=list, max_length=12)
    verification: Literal["Unverified", "Partially verified", "Verified"] = "Unverified"
    consent: bool = False

    @field_validator("email")
    @classmethod
    def email_format(cls, value):
        value = value.strip().lower()
        if value and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value

    @field_validator("website")
    @classmethod
    def website_format(cls, value):
        value = value.strip()
        if value and not re.fullmatch(r"https?://[^\s<>]+", value, re.I):
            raise ValueError("Website must be a public HTTP(S) URL.")
        return value


def score(lead):
    role = bool(re.search(r"owner|chief|ceo|cto|cmo|director|\bvp\b|vice president|head|manager", lead["designation"], re.I))
    verified = lead["verification"] == "Verified" and bool(lead["evidence"])
    factors = [
        {"factor": "Industry provided", "points": 20 if lead["industry"] else 0, "reason": "Industry provided." if lead["industry"] else "Industry unknown; no points."},
        {"factor": "Decision-maker role", "points": 25 if role else 0, "reason": "Title heuristically suggests decision authority." if role else "Decision authority unknown; no points."},
        {"factor": "Company relevance", "points": 20 if lead["company"] and lead["industry"] else 0, "reason": "Company and industry available for human review." if lead["industry"] else "Insufficient relevance information."},
        {"factor": "Contact completeness", "points": 15 if lead["email"] or lead["phone"] else 0, "reason": "Contact detail present, not independently verified." if lead["email"] or lead["phone"] else "No contact detail supplied."},
        {"factor": "Evidence quality", "points": 20 if verified else 10 if lead["evidence"] else 0, "reason": "User marked verified with references; verify independently." if verified else "References supplied but not validated." if lead["evidence"] else "No source references; no points."},
    ]
    value = sum(f["points"] for f in factors)
    classification = "Unverified" if lead["verification"] == "Unverified" else "Qualified" if value >= 65 else "Needs Review" if value >= 35 else "Not Qualified"
    return {"score": value, "classification": classification, "factors": factors, "disclaimer": "Transparent heuristic (0–100), not a validated prediction. Unknown information earns no points."}


def unpack(row):
    item = json.loads(row[0]); item["created_at"] = row[1]; item["updated_at"] = row[2]
    item.update(score(item)); return item


def duplicate(db, item, exclude=""):
    if item.get("email"):
        found = db.execute("SELECT id FROM leads WHERE workspace_id=? AND lower(json_extract(data,'$.email'))=? AND id!=?", (workspace_id(), item["email"].lower(), exclude)).fetchone()
        if found: return found[0]
    key = (" ".join(item.get("full_name", "").casefold().split()), " ".join(item["company"].casefold().split()))
    if key[0]:
        for (lead_id, payload) in db.execute("SELECT id,data FROM leads WHERE workspace_id=? AND id!=?", (workspace_id(), exclude)):
            saved = json.loads(payload)
            if key == (" ".join(saved.get("full_name", "").casefold().split()), " ".join(saved["company"].casefold().split())): return lead_id
    return None


@router.get("")
def list_leads(q: str = Query("", max_length=200), status: str = "", priority: str = "", campaign_id: str = "", classification: str = "", sort: str = "updated_at", page: int = Query(1, ge=1), per_page: int = Query(50, ge=1, le=200)):
    with database() as db: rows = db.execute("SELECT data,created,updated FROM leads WHERE workspace_id=? ORDER BY updated DESC", (workspace_id(),)).fetchall()
    items = [unpack(row) for row in rows]
    if q: items = [x for x in items if q.casefold() in json.dumps(x, ensure_ascii=False).casefold()]
    if status: items = [x for x in items if x["status"] == status]
    if priority: items = [x for x in items if x["priority"] == priority]
    if campaign_id: items = [x for x in items if x["campaign_id"] == campaign_id]
    if classification: items = [x for x in items if x["classification"] == classification]
    if sort in {"score", "company", "created_at", "updated_at"}: items.sort(key=lambda x: x[sort], reverse=sort in {"score", "created_at", "updated_at"})
    total = len(items); start = (page - 1) * per_page
    return {"items": items[start:start + per_page], "total": total, "page": page, "per_page": per_page}


@router.post("", status_code=201)
def create_lead(data: LeadInput):
    item = data.model_dump(); item["id"] = uuid4().hex
    with database() as db:
        dup = duplicate(db, item)
        if dup: raise HTTPException(409, f"Duplicate lead matches existing record {dup}.")
        if item["campaign_id"] and not db.execute("SELECT 1 FROM campaigns WHERE id=? AND workspace_id=?", (item["campaign_id"], workspace_id())).fetchone(): raise HTTPException(404, "Campaign not found.")
        stamp = now(); db.execute("INSERT INTO leads(id,created,updated,data,workspace_id) VALUES(?,?,?,?,?)", (item["id"], stamp, stamp, json.dumps(item), workspace_id()))
        db.execute("INSERT INTO analytics_events(id,event,campaign_id,lead_id,source,occurred,data,workspace_id) VALUES(?,?,?,?,?,?,?,?)", (uuid4().hex,"lead_created",item["campaign_id"],item["id"],"application",stamp,json.dumps({"lead_source":item["source"]}),workspace_id()))
    return unpack((json.dumps(item), stamp, stamp))


@router.get("/{lead_id}")
def get_lead(lead_id: str):
    with database() as db: row = db.execute("SELECT data,created,updated FROM leads WHERE id=? AND workspace_id=?", (lead_id, workspace_id())).fetchone()
    if not row: raise HTTPException(404, "Lead not found.")
    return unpack(row)


@router.put("/{lead_id}")
def update_lead(lead_id: str, data: LeadInput):
    item = data.model_dump(); item["id"] = lead_id
    with database() as db:
        row = db.execute("SELECT created,data FROM leads WHERE id=? AND workspace_id=?", (lead_id, workspace_id())).fetchone()
        if not row: raise HTTPException(404, "Lead not found.")
        dup = duplicate(db, item, lead_id)
        if dup: raise HTTPException(409, f"Duplicate lead matches existing record {dup}.")
        if item["campaign_id"] and not db.execute("SELECT 1 FROM campaigns WHERE id=? AND workspace_id=?", (item["campaign_id"], workspace_id())).fetchone(): raise HTTPException(404, "Campaign not found.")
        old = json.loads(row[1]); stamp = now(); db.execute("UPDATE leads SET updated=?,data=? WHERE id=? AND workspace_id=?", (stamp, json.dumps(item), lead_id, workspace_id())); created = row[0]
        if item["status"] != old.get("status"):
            event = "lead_qualified" if item["status"] == "Qualified" else "lead_disqualified" if item["status"] == "Disqualified" else "lead_status_changed"
            db.execute("INSERT INTO analytics_events(id,event,campaign_id,lead_id,source,occurred,data,workspace_id) VALUES(?,?,?,?,?,?,?,?)", (uuid4().hex,event,item["campaign_id"],lead_id,"application",stamp,json.dumps({"from":old.get("status"),"to":item["status"]}),workspace_id()))
    return unpack((json.dumps(item), created, stamp))


@router.delete("/{lead_id}", status_code=204)
def delete_lead(lead_id: str):
    with database() as db:
        if not db.execute("DELETE FROM leads WHERE id=? AND workspace_id=?", (lead_id, workspace_id())).rowcount: raise HTTPException(404, "Lead not found.")
    return Response(status_code=204)


@router.post("/discover")
def discover(data: dict):
    company = str(data.get("company", "")).strip()[:200]; industry = str(data.get("industry", "")).strip()[:160]
    if not company or not industry: raise HTTPException(422, "Company and industry are required.")
    titles = ["Operations Director", "Procurement Manager", "Managing Director"]
    return {"mode": "brief-based candidates", "verified": False, "notice": "Unverified research prompts only; no companies or people were discovered or verified.", "candidates": [{"company": company, "industry": industry, "designation": title, "full_name": "", "email": "", "phone": "", "verification": "Unverified", "source": "Brief-based suggestion", "evidence": [], "notes": "Research prompt only; verify company and role from public evidence."} for title in titles]}


@router.post("/import")
def import_csv(data: dict):
    text = data.get("csv")
    if not isinstance(text, str) or len(text) > 2_000_000: raise HTTPException(422, "Provide CSV text up to 2 MB.")
    try:
        reader = csv.DictReader(io.StringIO(text)); headers = {h.strip().lower(): h for h in (reader.fieldnames or [])}
        if "company" not in headers: raise HTTPException(422, "CSV requires a company column.")
        created=[]; errors=[]; duplicates=[]
        with database() as db:
            for line, row in enumerate(reader, 2):
                try:
                    raw = {name: (row.get(header) or "").strip() for name, header in headers.items() if name in LeadInput.model_fields}
                    if raw.get("evidence"):
                        evidence = raw["evidence"]
                        try:
                            decoded = json.loads(evidence)
                            raw["evidence"] = decoded if isinstance(decoded, list) else [evidence]
                        except json.JSONDecodeError:
                            raw["evidence"] = [part.strip() for part in evidence.split(";") if part.strip()]
                    item = LeadInput.model_validate(raw).model_dump(); item["id"] = uuid4().hex; found = duplicate(db, item)
                    if found: duplicates.append({"row": line, "existing_id": found}); continue
                    if item["campaign_id"] and not db.execute("SELECT 1 FROM campaigns WHERE id=? AND workspace_id=?", (item["campaign_id"], workspace_id())).fetchone(): raise HTTPException(404, "Campaign not found.")
                    stamp=now(); db.execute("INSERT INTO leads(id,created,updated,data,workspace_id) VALUES(?,?,?,?,?)", (item["id"], stamp, stamp, json.dumps(item), workspace_id())); created.append(item["id"])
                    db.execute("INSERT INTO analytics_events(id,event,campaign_id,lead_id,source,occurred,data,workspace_id) VALUES(?,?,?,?,?,?,?,?)", (uuid4().hex,"lead_created",item["campaign_id"],item["id"],"imported",stamp,json.dumps({"lead_source":item["source"],"imported_at":stamp}),workspace_id()))
                except Exception as exc: errors.append({"row": line, "error": str(exc)[:300]})
        return {"created": len(created), "ids": created, "duplicates": duplicates, "errors": errors}
    except csv.Error as exc: raise HTTPException(422, "Malformed CSV.") from exc


@router.get("/export/csv")
def export_csv():
    with database() as db: rows=db.execute("SELECT data,created,updated FROM leads WHERE workspace_id=? ORDER BY created", (workspace_id(),)).fetchall()
    fields=list(LeadInput.model_fields)+["id","created_at","updated_at","score","classification"]
    out=io.StringIO(); writer=csv.DictWriter(out, fieldnames=fields, extrasaction="ignore"); writer.writeheader()
    for row in rows:
        item=unpack(row); item["evidence"]=json.dumps(item["evidence"]); writer.writerow(item)
    return Response(out.getvalue(), media_type="text/csv", headers={"Content-Disposition":"attachment; filename=leads.csv"})


@router.get("/export/json")
def export_json():
    with database() as db: rows=db.execute("SELECT data,created,updated FROM leads WHERE workspace_id=? ORDER BY created", (workspace_id(),)).fetchall()
    return {"items": [unpack(row) for row in rows], "exported_at": now()}