"""Data-backed campaign analytics; no inferred provider engagement."""
import csv
import io
import json
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Response

from .store import database, now, workspace_id

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def build_report(campaign_id="", start="", end=""):
    tenant = workspace_id()
    with database() as db:
        campaigns = {r["id"]: r for r in (json.loads(row[0]) for row in db.execute("SELECT data FROM campaigns WHERE workspace_id=?", (tenant,)))}
        leads = [json.loads(d) | {"created_at": c, "updated_at": u} for d,c,u in db.execute("SELECT data,created,updated FROM leads WHERE workspace_id=?", (tenant,))]
        events = []
        for event, campaign, lead, source, occurred, payload in db.execute(
            "SELECT event,campaign_id,lead_id,source,occurred,data FROM analytics_events WHERE workspace_id=?",
            (tenant,),
        ):
            events.append({**json.loads(payload), "event": event, "campaign_id": campaign,
                           "lead_id": lead, "source": source, "occurred_at": occurred})
    if campaign_id and campaign_id not in campaigns: raise HTTPException(404,"Campaign not found.")
    def within(value):
        day=value[:10]
        return (not start or day>=start) and (not end or day<=end)
    leads=[x for x in leads if (not campaign_id or x.get("campaign_id")==campaign_id) and within(x["created_at"])]
    events=[x for x in events if (not campaign_id or x["campaign_id"]==campaign_id) and within(x["occurred_at"])]
    total=len(leads); qualified=sum(x.get("status")=="Qualified" for x in leads); converted=sum(x.get("status")=="Converted" for x in leads); unqualified=sum(x.get("status")=="Disqualified" for x in leads)
    pct=lambda n,d: round(n/d*100,2) if d else None
    sources={}
    for lead in leads:
        key=lead.get("source") or "Unknown"; row=sources.setdefault(key,{"source":key,"leads":0,"qualified":0,"converted":0}); row["leads"]+=1; row["qualified"]+=lead.get("status")=="Qualified"; row["converted"]+=lead.get("status")=="Converted"
    comparisons=[]
    for key,campaign in campaigns.items():
        if campaign_id and campaign_id!=key: continue
        group=[x for x in leads if x.get("campaign_id")==key]; n=len(group); q=sum(x.get("status")=="Qualified" for x in group); conv=sum(x.get("status")=="Converted" for x in group)
        comparisons.append({"campaign_id":key,"campaign":campaign["brief"]["company"],"leads":n,"qualified":q,"converted":conv,"qualification_rate":pct(q,n),"customer_conversion_rate":pct(conv,n)})
    sync=[x for x in events if x["event"]=="crm_sync"]
    email_simulated=sum(x["event"]=="email_simulated" for x in events)
    email_accepted=sum(x["event"]=="email_sent" for x in events)
    return {"period":{"start":start or None,"end":end or None,"timezone":"UTC","basis":"Lead creation timestamp and event occurrence timestamp"},"campaign_filter":campaign_id or None,"source":"Application lead records and stored/imported events","kpis":{"total_leads":total,"qualified_leads":qualified,"unqualified_leads":unqualified,"converted_leads":converted,"qualification_rate_percent":pct(qualified,total),"customer_conversion_rate_percent":pct(converted,total),"qualification_denominator":"All leads created in selected period","customer_conversion_denominator":"All leads created in selected period"},"source_performance":list(sources.values()),"campaign_comparison":comparisons,"activity":events,"crm_metrics":{"sync_success":sum(x.get("status")=="success" for x in sync),"sync_failed":sum(x.get("status")=="failed" for x in sync),"notice":"Counts reflect recorded synchronization operations; MOCK operations are labelled simulated."},"email_metrics":{"sent":email_accepted,"failed":sum(x["event"]=="email_failed" for x in events),"delivered":sum(x["event"]=="email_delivered" for x in events),"opens":sum(x["event"]=="email_open" for x in events),"clicks":sum(x["event"]=="email_click" for x in events),"simulated":email_simulated,"notice":"Sent counts are messages accepted by Brevo, not confirmed delivered; delivery/open/click counts require attributed provider events or imports."}}


def filtered_report(campaign_id="", start="", end=""):
    for value in (start, end):
        if value:
            try:
                datetime.strptime(value, "%Y-%m-%d")
            except ValueError as exc:
                raise HTTPException(422, "Dates must use YYYY-MM-DD.") from exc
    if start and end and start > end:
        raise HTTPException(422, "Start date must not be after end date.")
    return build_report(campaign_id, start, end)


@router.get("")
def dashboard(campaign_id: str = "", start: str = "", end: str = ""):
    result = filtered_report(campaign_id, start, end)
    k=result["kpis"]; rec=[]
    measured=[x for x in result["campaign_comparison"] if x["qualification_rate"] is not None]
    if len(measured)>1:
        best=max(measured,key=lambda x:x["qualification_rate"]); rec.append({"kind":"Measured comparison","recommendation":f"Review {best['campaign']} for potentially reusable practices.","evidence":f"{best['qualification_rate']}% qualified ({best['qualified']}/{best['leads']}) in the selected period.","hypothesis":False})
    if k["total_leads"] and not k["converted_leads"]: rec.append({"kind":"Hypothesis","recommendation":"Review follow-up, qualification and conversion capture.","evidence":f"0 of {k['total_leads']} leads marked Converted in application data.","hypothesis":True})
    if not k["total_leads"]: rec.append({"kind":"Hypothesis","recommendation":"Add actual leads and record outcomes before optimizing.","evidence":"No leads exist in this campaign and period.","hypothesis":True})
    for source in result["source_performance"]:
        rec.append({"kind":"Measured source","recommendation":f"Review lead source '{source['source']}'.","evidence":f"{source['qualified']} qualified of {source['leads']} leads.","hypothesis":source["leads"]<5})
    result["recommendations"]=rec
    return result


def record_event(data, imported=False):
    allowed={"lead_created","lead_qualified","lead_disqualified","lead_status_changed","email_approved","email_sent","email_delivered","email_open","email_click","crm_sync"}
    event=data.get("event"); source="imported" if imported else data.get("source","manual")
    if not imported and source != "manual": raise HTTPException(403,"Verified-provider event ingestion is unavailable; use an attributed import.")
    if event not in allowed: raise HTTPException(422,"Unsupported analytics event.")
    if event in {"email_sent","email_delivered","email_open","email_click"} and source not in {"verified_provider","imported"}: raise HTTPException(422,"Email metrics require verified provider data or an attributed import.")
    cid=str(data.get("campaign_id", "")); lid=str(data.get("lead_id", "")); occurred=str(data.get("occurred_at") or now())
    try: datetime.fromisoformat(occurred.replace("Z","+00:00"))
    except ValueError as exc: raise HTTPException(422,"occurred_at must be an ISO timestamp.") from exc
    payload={k:v for k,v in data.items() if k not in {"event","source","campaign_id","lead_id","occurred_at"}}
    with database() as db:
        if cid and not db.execute("SELECT 1 FROM campaigns WHERE id=? AND workspace_id=?",(cid,workspace_id())).fetchone(): raise HTTPException(404,"Campaign not found.")
        if lid and not db.execute("SELECT 1 FROM leads WHERE id=? AND workspace_id=?",(lid,workspace_id())).fetchone(): raise HTTPException(404,"Lead not found.")
        if cid and lid and not db.execute("SELECT 1 FROM leads WHERE id=? AND workspace_id=? AND json_extract(data,'$.campaign_id')=?",(lid,workspace_id(),cid)).fetchone(): raise HTTPException(404,"Lead not found.")
        db.execute("INSERT INTO analytics_events(id,event,campaign_id,lead_id,source,occurred,data,workspace_id) VALUES(?,?,?,?,?,?,?,?)",(uuid4().hex,event,cid,lid,source,occurred,json.dumps(payload),workspace_id()))
    return {"recorded":True,"event":event,"source":source,"occurred_at":occurred}


@router.post("/events",status_code=201)
def add_event(data: dict):
    return record_event(data)


@router.post("/import")
def import_metrics(data: dict):
    text=data.get("csv")
    if not isinstance(text,str) or len(text)>1_000_000: raise HTTPException(422,"Provide metrics CSV up to 1 MB.")
    reader=csv.DictReader(io.StringIO(text)); names={h.strip().lower() for h in (reader.fieldnames or [])}
    if not {"event","occurred_at"}<=names: raise HTTPException(422,"CSV requires event and occurred_at columns.")
    count=0; errors=[]
    for line,row in enumerate(reader,2):
        data={k.strip().lower():v for k,v in row.items() if k}
        try: record_event(data,imported=True); count+=1
        except Exception as exc: errors.append({"row":line,"error":str(exc)[:240]})
    return {"imported":count,"errors":errors,"source":"imported","imported_at":now()}


@router.get("/export/csv")
def export_csv(campaign_id: str = "", start: str = "", end: str = ""):
    data=filtered_report(campaign_id,start,end); out=io.StringIO(); writer=csv.DictWriter(out,fieldnames=["metric","value","period_start","period_end","campaign_filter","source"]);writer.writeheader()
    for key,value in data["kpis"].items(): writer.writerow({"metric":key,"value":value,"period_start":start,"period_end":end,"campaign_filter":data["campaign_filter"] or "all","source":data["source"]})
    return Response(out.getvalue(),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=campaign-kpis.csv"})


@router.get("/export/json")
def export_json(campaign_id: str = "", start: str = "", end: str = ""):
    return dashboard(campaign_id, start, end)