"""Authenticated Calendar API client factory and approval guard."""
from fastapi import HTTPException
from app.services.google_auth import get_credentials
from app.safety.approval import require_approval

def get_authorized_service():
    credentials=get_credentials()
    if not credentials:raise HTTPException(503,"Connect Google Calendar with OAuth before using this operation.")
    from googleapiclient.discovery import build
    return build("calendar","v3",credentials=credentials,cache_discovery=False)

def create_event(event:dict,approval_id:str):
    require_approval(approval_id)
    return get_authorized_service().events().insert(calendarId="primary",body=event).execute()
