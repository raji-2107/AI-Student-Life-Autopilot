import json
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services.store import connect, log
router=APIRouter(prefix="/approvals",tags=["approvals"])
class ApprovalDraft(BaseModel): action_type:str="task.create"; source:str="manual"; proposed:dict
@router.get("/")
def list_approvals():
 db=connect(); items=[dict(r) for r in db.execute("SELECT * FROM approvals ORDER BY created_at DESC")]; db.close()
 for i in items:
  try:i['proposed']=json.loads(i['proposed']); i['result']=json.loads(i['result']) if i['result'] else None
  except Exception:pass
 return {"items":items,"persisted":True}
@router.post("/")
def create_approval(draft:ApprovalDraft):
 if draft.action_type not in {"task.create","calendar.create","calendar.update","calendar.delete","email.send"}: raise HTTPException(422,"Unsupported action type")
 db=connect(); ident=uuid4().hex; now=datetime.now(timezone.utc).isoformat(); proposed=json.dumps(draft.proposed); db.execute("INSERT INTO approvals(id,action_type,source,proposed,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",(ident,draft.action_type,draft.source,proposed,"Pending",now,now)); log(db,draft.source,"Approval requested",draft.action_type,"pending",ident)
 from app.routes.tasks import sheet_sync
 sheet=sheet_sync("approval",{"id":ident,"action_type":draft.action_type,"source":draft.source,"proposed":proposed,"status":"Pending","result":"","created_at":now,"updated_at":now}); db.commit(); db.close(); return {"id":ident,"status":"Pending","action_type":draft.action_type,"proposed":draft.proposed,"sheets_sync":sheet}
@router.post("/{approval_id}/{decision}")
def decide(approval_id:str,decision:str,edited:dict|None=None):
 if decision not in {"approve","reject"}: raise HTTPException(404,"Decision must be approve or reject")
 db=connect(); row=db.execute("SELECT * FROM approvals WHERE id=?",(approval_id,)).fetchone()
 if not row: db.close(); raise HTTPException(404,"Approval not found")
 if row['status']!="Pending": db.close(); raise HTTPException(409,"Approval was already decided")
 claim=db.execute("UPDATE approvals SET status='Executing' WHERE id=? AND status='Pending'",(approval_id,))
 if not claim.rowcount: db.close(); raise HTTPException(409,"Approval is already being processed")
 db.commit(); now=datetime.now(timezone.utc).isoformat()
 if decision=="reject":
  db.execute("UPDATE approvals SET status='Rejected',updated_at=? WHERE id=?",(now,approval_id)); log(db,row['source'],"User rejected action",row['action_type'],"rejected",approval_id)
  from app.routes.tasks import sheet_sync
  sheet=sheet_sync("approval",{"id":approval_id,"action_type":row['action_type'],"source":row['source'],"proposed":row['proposed'],"status":"Rejected","result":"","created_at":row['created_at'],"updated_at":now}); db.commit(); db.close(); return {"status":"Rejected","executed":False,"sheets_sync":sheet}
 proposed=edited or json.loads(row['proposed']); result={"executed":False,"status":"not_configured","detail":"External integrations are not configured; approval was recorded but no external action was executed."}
 if row['action_type']=="task.create":
  from app.routes.tasks import TaskIn, create_task
  try:
   task=create_task(TaskIn(**proposed)); result={"executed":True,"status":"completed","task":task}
  except Exception as exc:result={"executed":False,"status":"failed","detail":str(exc)[:300]}
 elif row['action_type']=="email.send":
  from app.routes.email import send_approved_email, SendDraft
  try:
   proposed=SendDraft(**proposed).model_dump(mode="json")
   sent=send_approved_email(proposed); result={"executed":True,"status":"completed","message_id":sent.get("id")}
  except Exception as exc:
   result={"executed":False,"status":"failed","detail":str(exc)[:300]}
 elif row['action_type']=="calendar.create":
  from app.routes.calendar import EventDraft, _execute_event
  try:
   created=_execute_event(EventDraft(**proposed)); result={"executed":bool(created.get("created")),"status":"completed" if created.get("created") else "duplicate","event_id":created.get("event",{}).get("id"),"detail":"Calendar API confirmed the event." if created.get("created") else "An equivalent event already exists."}
  except Exception as exc:result={"executed":False,"status":"failed","detail":str(exc)[:300]}
 elif row['action_type'] in {"calendar.update","calendar.delete"}:
  from app.routes.calendar import execute_event_change
  try:result=execute_event_change(row['action_type'],proposed)
  except Exception as exc:result={"executed":False,"status":"failed","detail":str(exc)[:300]}
 db.execute("UPDATE approvals SET status='Approved',proposed=?,result=?,updated_at=? WHERE id=?",(json.dumps(proposed),json.dumps(result),now,approval_id)); log(db,row['source'],"User approved action",row['action_type'],result['status'],approval_id)
 from app.routes.tasks import sheet_sync
 sheet=sheet_sync("approval",{"id":approval_id,"action_type":row['action_type'],"source":row['source'],"proposed":json.dumps(proposed),"status":"Approved","result":json.dumps(result),"created_at":row['created_at'],"updated_at":now}); db.commit(); db.close(); return {"status":"Approved","execution_status":result.get("status"),"sheets_sync":sheet,**{k:v for k,v in result.items() if k!="status"}}
