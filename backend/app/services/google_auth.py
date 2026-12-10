"""Single-user local OAuth credential handling. Tokens are encrypted at rest."""
import json, os
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

TOKEN_FILE=Path(__file__).resolve().parents[2]/".google_token.enc"
SCOPES=["https://www.googleapis.com/auth/gmail.readonly","https://www.googleapis.com/auth/gmail.send","https://www.googleapis.com/auth/calendar.events","https://www.googleapis.com/auth/spreadsheets"]
def _fernet():
 key=os.getenv("TOKEN_ENCRYPTION_KEY")
 if not key: raise HTTPException(503,"Set TOKEN_ENCRYPTION_KEY in backend .env to enable encrypted Google token storage.")
 try:return Fernet(key.encode())
 except Exception: raise HTTPException(500,"TOKEN_ENCRYPTION_KEY must be a valid Fernet key.")
def client_config():
 cid=os.getenv("GOOGLE_CLIENT_ID"); secret=os.getenv("GOOGLE_CLIENT_SECRET")
 if not cid or not secret: raise HTTPException(503,"Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in backend .env first.")
 return {"web":{"client_id":cid,"client_secret":secret,"auth_uri":"https://accounts.google.com/o/oauth2/auth","token_uri":"https://oauth2.googleapis.com/token","redirect_uris":[os.getenv("GOOGLE_REDIRECT_URI","http://localhost:8000/api/oauth/callback")]}}
def save_credentials(credentials):TOKEN_FILE.write_bytes(_fernet().encrypt(credentials.to_json().encode()))
def get_credentials():
 if not TOKEN_FILE.exists():return None
 try:
  from google.oauth2.credentials import Credentials
  raw=_fernet().decrypt(TOKEN_FILE.read_bytes()).decode(); creds=Credentials.from_authorized_user_info(json.loads(raw),SCOPES)
  if creds.expired and creds.refresh_token:
   from google.auth.transport.requests import Request
   try:creds.refresh(Request()); save_credentials(creds)
   except Exception as exc:raise HTTPException(503,"Google OAuth token refresh failed; reconnect the Google account.") from exc
  return creds if creds.valid else None
 except (InvalidToken,ValueError,KeyError):raise HTTPException(500,"Stored Google credentials could not be decrypted or parsed. Disconnect and reconnect.")
