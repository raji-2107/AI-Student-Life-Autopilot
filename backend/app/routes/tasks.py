from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from app.services.store import connect, log, as_dict

router = APIRouter(prefix="/tasks", tags=["tasks"])
def sheet_sync(action, payload):
    import os
    if not os.getenv("GOOGLE_SHEETS_ID"): return {"status":"local_only"}
    try:
        from app.services import sheets_service
        if not sheets_service.configured(): return {"status":"not_connected","detail":"Google OAuth is not connected; task is stored locally only."}
        if action=="delete":sheets_service.delete_task(payload)
        elif action=="approval":sheets_service.sync_approval(payload)
        elif action!="read":sheets_service.upsert_task(payload)
        return {"status":"synced"}
    except Exception as exc: return {"status":"failed","detail":str(exc)[:240]}
class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=4000)
    category: str = "Personal"
    priority: str = "Normal"
    deadline: str | None = None
    notes: str = ""
    status: str = "Pending"

@router.get("/")
def list_tasks(category: str | None = None, status: str | None = None, search: str | None = None, sort: str = "deadline"):
    db=connect(); sql="SELECT * FROM tasks WHERE 1=1"; args=[]
    if category: sql += " AND category=?"; args.append(category)
    if status: sql += " AND status=?"; args.append(status)
    if search: sql += " AND (title LIKE ? OR description LIKE ? OR notes LIKE ?)"; args += [f"%{search}%"]*3
    order="deadline IS NULL, deadline" if sort=="deadline" else "created_at DESC"
    rows=[dict(x) for x in db.execute(sql+" ORDER BY "+order,args).fetchall()]; db.close()
    sync=sheet_sync("read",None)
    if sync.get("status")=="synced":
        from app.services.sheets_service import get_tasks
        try:
            rows=get_tasks()
            if category:rows=[r for r in rows if r['category']==category]
            if status:rows=[r for r in rows if r['status']==status]
            if search:rows=[r for r in rows if search.lower() in (r['title']+r['description']+r['notes']).lower()]
            rows.sort(key=lambda r:(not bool(r['deadline']),r['deadline'] or "") if sort=="deadline" else r['created_at'],reverse=sort!="deadline")
        except Exception as exc:sync={"status":"failed","detail":str(exc)[:240]}
    return {"items":rows,"persisted":True,"sheets_sync":sync}

@router.post("/")
def create_task(task: TaskIn):
    if task.category not in {"College","Placement","Personal"}: raise HTTPException(422,"Invalid category")
    if task.priority not in {"Low","Normal","High"}: raise HTTPException(422,"Invalid priority")
    if task.status not in {"Pending","Completed"}: raise HTTPException(422,"Invalid status")
    if task.deadline:
        try: datetime.fromisoformat(task.deadline)
        except ValueError: raise HTTPException(422,"Deadline must be an ISO date or datetime")
    db=connect(); now=datetime.now(timezone.utc).isoformat(); ident=uuid4().hex
    db.execute("INSERT INTO tasks(id,title,description,category,priority,deadline,status,notes,source,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(ident,task.title.strip(),task.description,task.category,task.priority,task.deadline,task.status,task.notes,"manual",now,now))
    log(db,"manual","Task created", "task.create","completed",ident); db.commit(); row=dict(db.execute("SELECT * FROM tasks WHERE id=?",(ident,)).fetchone()); db.close(); row["sheets_sync"]=sheet_sync("upsert",row); return row

@router.patch("/{task_id}")
def update_task(task_id:str, patch:dict):
    allowed={"title","description","category","priority","deadline","status","notes"}; values={k:v for k,v in patch.items() if k in allowed}
    if not values: raise HTTPException(422,"No editable fields provided")
    if "status" in values and values["status"] not in {"Pending","Completed"}: raise HTTPException(422,"Invalid status")
    if "category" in values and values["category"] not in {"College","Placement","Personal"}: raise HTTPException(422,"Invalid category")
    if "priority" in values and values["priority"] not in {"Low","Normal","High"}: raise HTTPException(422,"Invalid priority")
    if "title" in values and (not isinstance(values["title"],str) or not values["title"].strip() or len(values["title"])>200): raise HTTPException(422,"Title must contain 1 to 200 characters")
    if "deadline" in values and values["deadline"] is not None:
        try:datetime.fromisoformat(values["deadline"])
        except (ValueError,TypeError):raise HTTPException(422,"Deadline must be an ISO date or datetime")
    db=connect(); row=db.execute("SELECT id FROM tasks WHERE id=?",(task_id,)).fetchone()
    if not row: db.close(); raise HTTPException(404,"Task not found")
    values["updated_at"]=datetime.now(timezone.utc).isoformat(); sql=", ".join(f"{k}=?" for k in values)
    db.execute(f"UPDATE tasks SET {sql} WHERE id=?",[*values.values(),task_id]); log(db,"manual","Task updated","task.update","completed",task_id); db.commit(); result=dict(db.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()); db.close(); result["sheets_sync"]=sheet_sync("upsert",result); return result

@router.delete("/{task_id}")
def delete_task(task_id:str):
    db=connect(); cur=db.execute("DELETE FROM tasks WHERE id=?",(task_id,));
    if not cur.rowcount: db.close(); raise HTTPException(404,"Task not found")
    log(db,"manual","Task deleted","task.delete","completed",task_id); db.commit(); db.close(); return {"deleted":True,"id":task_id,"sheets_sync":sheet_sync("delete",task_id)}

@router.get("/dashboard")
def dashboard():
    db=connect(); rows=[dict(r) for r in db.execute("SELECT * FROM tasks ORDER BY deadline IS NULL,deadline")];
    sync=sheet_sync("read",None)
    if sync.get("status")=="synced":
        from app.services.sheets_service import get_tasks
        try:rows=get_tasks()
        except Exception as exc:sync={"status":"failed","detail":str(exc)[:240]}
    today=datetime.now().date().isoformat()
    categories={c:{"pending":sum(r['category']==c and r['status']=='Pending' for r in rows),"completed":sum(r['category']==c and r['status']=='Completed' for r in rows)} for c in ("College","Placement","Personal")}
    pending_rows=[r for r in rows if r['status']=='Pending']
    stats={"total":len(rows),"completed":sum(r['status']=='Completed' for r in rows),"pending":len(pending_rows),"high_priority":sum(r['priority']=='High' and r['status']=='Pending' for r in rows),"upcoming":sum(bool(r['deadline']) and r['status']=='Pending' and today<=r['deadline'][:10] for r in rows),"by_category":{c:v['pending'] for c,v in categories.items()},"category_chart":[{"category":c,**v} for c,v in categories.items()],"today_schedule":[r for r in pending_rows if r['deadline'] and r['deadline'][:10]==today],"tasks":pending_rows[:8],"activities":[dict(r) for r in db.execute("SELECT * FROM activities ORDER BY created_at DESC LIMIT 8")],"storage":"Google Sheets" if sync.get("status")=="synced" else "local SQLite","sheets_sync":sync}; db.close(); return stats
