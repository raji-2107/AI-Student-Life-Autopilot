import json
from fastapi import APIRouter
from pydantic import BaseModel
from app.services.store import connect, log
router=APIRouter(tags=["workspace"])
@router.get("/activity")
def activity():
 db=connect(); items=[dict(r) for r in db.execute("SELECT * FROM activities ORDER BY created_at DESC LIMIT 200")]; db.close(); return {"items":items}
@router.get("/profile")
def get_profile():
 db=connect(); row=db.execute("SELECT data FROM profile WHERE id=1").fetchone(); db.close(); return json.loads(row[0]) if row else {"name":"","school":"","program":"","year":"","gpa":None,"skills":[]}
@router.put("/profile")
def save_profile(profile:dict):
 db=connect(); db.execute("INSERT INTO profile(id,data) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data",(json.dumps(profile),)); log(db,"settings","Student profile updated","profile.update","completed")
 import os
 sync="local_only"
 if os.getenv("GOOGLE_SHEETS_ID"):
  try:
   from app.services import sheets_service
   if sheets_service.configured():sheets_service.sync_profile(profile);sync="synced"
   else:sync="not_connected"
  except Exception as exc:sync="failed";log(db,"sheets","Profile sync failed","profile.sync","failed",str(exc))
 db.commit(); db.close(); return {**profile,"sheets_sync":{"status":sync}}
@router.get("/integrations")
def integrations():
 from app.routes.email import email_status
 from app.routes.calendar import calendar_status
 from app.routes.oauth import status as oauth_status
 import os
 connected=oauth_status().get("connected",False)
 return {"google":oauth_status(),"gmail":email_status(),"calendar":calendar_status(),"llm":{"status":"configured" if os.getenv("OPENAI_API_KEY") else "not_configured"},"sheets":{"status":"connected" if connected and os.getenv("GOOGLE_SHEETS_ID") else "not_configured","detail":"Tasks sync to the Tasks tab when both Google OAuth and GOOGLE_SHEETS_ID are set; local SQLite remains the fallback."}}
