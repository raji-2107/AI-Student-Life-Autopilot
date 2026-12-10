"""Authenticated Gmail API client factory."""
from fastapi import HTTPException
from app.services.google_auth import get_credentials

def get_authorized_service():
    credentials=get_credentials()
    if not credentials:raise HTTPException(503,"Connect Gmail with Google OAuth before using this operation.")
    from googleapiclient.discovery import build
    return build("gmail","v1",credentials=credentials,cache_discovery=False)
