import base64, os
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr, Field
from app.services import google_auth
from app.services.store import connect, log
router=APIRouter(prefix="/email",tags=["email intake"])
def gmail():
 creds=google_auth.get_credentials()
 if not creds:raise HTTPException(503,"Connect Gmail with Google OAuth before reading or sending messages.")
 from googleapiclient.discovery import build
 return build("gmail","v1",credentials=creds,cache_discovery=False)
@router.get("/status")
def email_status():
 return {"status":"connected" if google_auth.get_credentials() else "not_connected","configured":bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET")),"detail":"Use Settings → Connect Google to authorize Gmail."}
@router.get("/messages")
def messages(q:str="newer_than:30d",limit:int=25):
 if not 1<=limit<=100:raise HTTPException(422,"limit must be from 1 to 100")
 service=gmail(); db=connect(); items=[]
 try:
  result=service.users().messages().list(userId="me",q=q,maxResults=limit).execute()
  for item in result.get("messages",[]):
   ident=item["id"]; msg=service.users().messages().get(userId="me",id=ident,format="metadata",metadataHeaders=["Subject","From","Date"]).execute(); headers={h["name"].lower():h["value"] for h in msg.get("payload",{}).get("headers",[])}; subject=headers.get("subject","(No subject)"); sender=headers.get("from",""); text=(subject+" "+msg.get("snippet","")).lower(); category="Placement" if any(w in text for w in ("placement","interview","recruitment","drive","hiring")) else "College" if any(w in text for w in ("assignment","exam","campus","lecture","university","deadline")) else "Personal"
   try:
    from app.agents.classifier import classify
    category=str(classify(subject+"\n"+msg.get("snippet",""))["category"])
   except Exception:pass
   existing=db.execute("SELECT id FROM processed_emails WHERE id=?",(ident,)).fetchone()
   if not existing:db.execute("INSERT INTO processed_emails VALUES(?,?,?,?,?,?,?)",(ident,subject,sender,headers.get("date",""),category,msg.get("snippet",""),datetime.now(timezone.utc).isoformat())); log(db,"gmail","Message classified", "email.process","completed",ident)
   items.append({"id":ident,"subject":subject,"sender":sender,"received":headers.get("date",""),"category":category,"snippet":msg.get("snippet",""),"duplicate":bool(existing)})
  db.commit(); return {"items":items,"count":len(items)}
 except Exception as exc:
  db.rollback()
  from googleapiclient.errors import HttpError
  if isinstance(exc,HttpError):raise HTTPException(502,f"Gmail API request failed (HTTP {exc.resp.status}).")
  raise HTTPException(502,"Gmail message retrieval failed.")
 finally:db.close()
class SendDraft(BaseModel):to:EmailStr;subject:str=Field(min_length=1,max_length=200);body:str=Field(min_length=1,max_length=10000)
@router.post("/send-approval")
def send_approval(draft:SendDraft):
 from app.routes.approvals import ApprovalDraft,create_approval
 return create_approval(ApprovalDraft(action_type="email.send",source="manual",proposed=draft.model_dump(mode="json")))
def send_approved_email(proposed):
 from email.message import EmailMessage
 message=EmailMessage(); message["To"]=proposed["to"]; message["Subject"]=proposed["subject"]; message.set_content(proposed["body"])
 raw=base64.urlsafe_b64encode(message.as_bytes()).decode()
 service=gmail(); sent=service.users().messages().send(userId="me",body={"raw":raw}).execute()
 if not sent.get("id"):raise HTTPException(502,"Gmail API did not return a message ID.")
 confirmed=service.users().messages().get(userId="me",id=sent["id"],format="minimal").execute()
 if confirmed.get("id")!=sent["id"]:raise HTTPException(502,"Gmail send could not be verified.")
 return {"id":sent["id"],"threadId":sent.get("threadId"),"verified":True}
