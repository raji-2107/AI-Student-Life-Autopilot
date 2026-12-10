"""Approval claim check used immediately before an external executor runs."""
from fastapi import HTTPException
from app.services.store import connect

def require_approval(action_id:str)->dict:
    db=connect(); row=db.execute("SELECT * FROM approvals WHERE id=?",(action_id,)).fetchone(); db.close()
    if not row:raise HTTPException(404,"Approval request not found")
    if row["status"]!="Executing":raise HTTPException(403,"This action has no active approval claim")
    return dict(row)
