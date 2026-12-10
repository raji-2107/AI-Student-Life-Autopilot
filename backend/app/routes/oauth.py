import os, secrets
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from fastapi import APIRouter, HTTPException, Request
from app.services import google_auth
router=APIRouter(prefix="/oauth",tags=["Google OAuth"])
def signer():return URLSafeTimedSerializer(os.getenv("OAUTH_STATE_SECRET",os.getenv("TOKEN_ENCRYPTION_KEY","")))
@router.get("/status")
def status():
 try:return {"configured":bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET")),"connected":google_auth.get_credentials() is not None}
 except HTTPException as e:return {"configured":True,"connected":False,"detail":e.detail}
@router.post("/connect")
def connect():
 google_auth._fernet()
 from google_auth_oauthlib.flow import Flow
 flow=Flow.from_client_config(google_auth.client_config(),scopes=google_auth.SCOPES); flow.redirect_uri=os.getenv("GOOGLE_REDIRECT_URI","http://localhost:8000/api/oauth/callback")
 signed=signer().dumps(secrets.token_urlsafe(24)); url,_=flow.authorization_url(access_type="offline",include_granted_scopes="true",prompt="consent",state=signed)
 return {"url":url}
@router.get("/callback")
def callback(request:Request,state:str,code:str|None=None,error:str|None=None):
 if error: raise HTTPException(400,"Google authorization was not completed.")
 if not code:raise HTTPException(400,"Google did not return an authorization code.")
 try:signer().loads(state,max_age=600)
 except (BadSignature,SignatureExpired):raise HTTPException(400,"OAuth state expired or did not match; restart the connection.")
 from google_auth_oauthlib.flow import Flow
 flow=Flow.from_client_config(google_auth.client_config(),scopes=google_auth.SCOPES,state=state); flow.redirect_uri=os.getenv("GOOGLE_REDIRECT_URI","http://localhost:8000/api/oauth/callback"); flow.fetch_token(authorization_response=str(request.url)); google_auth.save_credentials(flow.credentials)
 return RedirectResponse(os.getenv("FRONTEND_ORIGIN","http://localhost:5173")+"/settings?google=connected")
@router.delete("/disconnect")
def disconnect():
 google_auth.TOKEN_FILE.unlink(missing_ok=True); return {"connected":False}
