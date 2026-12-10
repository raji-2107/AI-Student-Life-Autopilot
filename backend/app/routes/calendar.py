from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.services import google_auth
from app.services.store import connect, log
router=APIRouter(prefix="/calendar",tags=["calendar"])
def calendar_service():
 creds=google_auth.get_credentials()
 if not creds:raise HTTPException(503,"Connect Google Calendar with OAuth first.")
 from googleapiclient.discovery import build
 return build("calendar","v3",credentials=creds,cache_discovery=False)
@router.get("/status")
def calendar_status():return {"status":"connected" if google_auth.get_credentials() else "not_connected","configured":bool(__import__('os').getenv("GOOGLE_CLIENT_ID") and __import__('os').getenv("GOOGLE_CLIENT_SECRET")),"detail":"Google Calendar access requires OAuth authorization."}
@router.get("/events")
def events():
 svc=calendar_service(); now=datetime.now(timezone.utc).isoformat(); end=(datetime.now(timezone.utc)+timedelta(days=90)).isoformat()
 try:data=svc.events().list(calendarId="primary",timeMin=now,timeMax=end,singleEvents=True,orderBy="startTime",maxResults=100).execute(); return {"items":data.get("items",[])}
 except Exception as exc:
  from googleapiclient.errors import HttpError
  if isinstance(exc,HttpError):raise HTTPException(502,f"Calendar API request failed (HTTP {exc.resp.status}).")
  raise HTTPException(502,"Calendar event retrieval failed.")
class EventDraft(BaseModel):summary:str=Field(min_length=1,max_length=200);description:str="";start:str;end:str;time_zone:str="UTC"
@router.post("/events")
def create_event(event:EventDraft):
 return request_event_approval(event)
def _execute_event(event:EventDraft):
 try:
  start=datetime.fromisoformat(event.start); end=datetime.fromisoformat(event.end)
  zone=ZoneInfo(event.time_zone)
  if start.tzinfo is None:start=start.replace(tzinfo=zone)
  if end.tzinfo is None:end=end.replace(tzinfo=zone)
  if end<=start:raise ValueError("End must be after start")
 except (ValueError,ZoneInfoNotFoundError) as e:raise HTTPException(422,f"Invalid event date or timezone: {e}")
 service=calendar_service(); existing=service.events().list(calendarId="primary",q=event.summary,timeMin=start.isoformat(),timeMax=end.isoformat(),singleEvents=True).execute().get("items",[])
 if existing:return {"created":False,"duplicate":True,"event":existing[0]}
 body={"summary":event.summary,"description":event.description,"start":{"dateTime":start.isoformat(),"timeZone":event.time_zone},"end":{"dateTime":end.isoformat(),"timeZone":event.time_zone}}
 item=service.events().insert(calendarId="primary",body=body).execute(); confirmed=service.events().get(calendarId="primary",eventId=item["id"]).execute()
 if confirmed.get("id")!=item.get("id"):raise HTTPException(502,"Calendar event creation could not be verified.")
 db=connect(); db.execute("INSERT OR IGNORE INTO calendar_events(id,summary,start,end,created_at) VALUES(?,?,?,?,?)",(item.get("id"),event.summary,start.isoformat(),end.isoformat(),datetime.now(timezone.utc).isoformat())); log(db,"calendar","Calendar event created","calendar.create","completed",item.get("id","")); db.commit(); db.close(); return {"created":True,"event":confirmed}
@router.post("/events/approval")
def request_event_approval(event:EventDraft):
 from app.routes.approvals import ApprovalDraft,create_approval
 return create_approval(ApprovalDraft(action_type="calendar.create",source="manual",proposed=event.model_dump()))

@router.post("/events/{event_id}/delete-approval")
def request_delete(event_id:str):
 from app.routes.approvals import ApprovalDraft,create_approval
 return create_approval(ApprovalDraft(action_type="calendar.delete",source="calendar",proposed={"event_id":event_id}))

@router.post("/events/{event_id}/update-approval")
def request_update(event_id:str,event:EventDraft):
 from app.routes.approvals import ApprovalDraft,create_approval
 return create_approval(ApprovalDraft(action_type="calendar.update",source="calendar",proposed={"event_id":event_id,"event":event.model_dump()}))

def execute_event_change(action:str,proposed:dict):
 service=calendar_service(); event_id=proposed["event_id"]
 if action=="calendar.delete":
  service.events().delete(calendarId="primary",eventId=event_id).execute()
  from googleapiclient.errors import HttpError
  try:service.events().get(calendarId="primary",eventId=event_id).execute(); raise HTTPException(502,"Calendar delete could not be verified.")
  except HttpError as exc:
   if getattr(exc,"resp",None) is None or exc.resp.status!=404:raise
  db=connect(); db.execute("DELETE FROM calendar_events WHERE id=?",(event_id,)); log(db,"calendar","Calendar event deleted","calendar.delete","completed",event_id); db.commit(); db.close(); return {"executed":True,"status":"completed","event_id":event_id}
 draft=EventDraft(**proposed["event"])
 start=datetime.fromisoformat(draft.start);end=datetime.fromisoformat(draft.end);zone=ZoneInfo(draft.time_zone)
 if start.tzinfo is None:start=start.replace(tzinfo=zone)
 if end.tzinfo is None:end=end.replace(tzinfo=zone)
 if end<=start:raise HTTPException(422,"Event end must be after start")
 updated=service.events().patch(calendarId="primary",eventId=event_id,body={"summary":draft.summary,"description":draft.description,"start":{"dateTime":start.isoformat(),"timeZone":draft.time_zone},"end":{"dateTime":end.isoformat(),"timeZone":draft.time_zone}}).execute()
 verified=service.events().get(calendarId="primary",eventId=event_id).execute()
 if verified.get("summary")!=draft.summary or verified.get("start",{}).get("dateTime")!=start.isoformat():raise HTTPException(502,"Calendar update could not be verified.")
 db=connect();db.execute("UPDATE calendar_events SET summary=?,start=?,end=? WHERE id=?",(draft.summary,start.isoformat(),end.isoformat(),event_id));log(db,"calendar","Calendar event updated","calendar.update","completed",event_id);db.commit();db.close();return {"executed":True,"status":"completed","event_id":updated.get("id")}
