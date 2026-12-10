"""Single-workspace password authentication with PBKDF2 hashes and revocable sessions."""
import hashlib, hmac, os, secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from fastapi import HTTPException
from app.services.store import connect

SECRET_FILE=Path(__file__).resolve().parents[2]/".auth_secret"
PBKDF2_ROUNDS=310_000

def _secret()->str:
    configured=os.getenv("AUTH_SECRET")
    if configured:return configured
    if not SECRET_FILE.exists():SECRET_FILE.write_text(secrets.token_urlsafe(48),encoding="utf-8")
    return SECRET_FILE.read_text(encoding="utf-8").strip()

def _serializer():return URLSafeTimedSerializer(_secret(),salt="student-autopilot-session-v1")

def ensure_auth_tables():
    db=connect(); db.executescript("""
      CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT NOT NULL UNIQUE,name TEXT NOT NULL,password_hash TEXT NOT NULL,department TEXT NOT NULL,college TEXT NOT NULL,created_at TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS auth_sessions(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,expires_at TEXT NOT NULL,revoked INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL,FOREIGN KEY(user_id) REFERENCES users(id));
    """);db.commit();db.close()

def hash_password(password:str)->str:
    salt=secrets.token_bytes(16); digest=hashlib.pbkdf2_hmac("sha256",password.encode(),salt,PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${salt.hex()}${digest.hex()}"

def verify_password(password:str,encoded:str)->bool:
    try:scheme,rounds,salt_hex,hash_hex=encoded.split("$");
    except ValueError:return False
    if scheme!="pbkdf2_sha256":return False
    actual=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt_hex),int(rounds))
    return hmac.compare_digest(actual.hex(),hash_hex)

def create_user_session(user_id:str,remember:bool=False)->dict:
    ensure_auth_tables();now=datetime.now(timezone.utc);ttl=timedelta(days=30) if remember else timedelta(hours=12);expires=now+ttl;sid=secrets.token_urlsafe(32)
    db=connect();db.execute("INSERT INTO auth_sessions(id,user_id,expires_at,created_at) VALUES(?,?,?,?)",(sid,user_id,expires.isoformat(),now.isoformat()));user=db.execute("SELECT id,email,name,department,college FROM users WHERE id=?",(user_id,)).fetchone();db.commit();db.close()
    token=_serializer().dumps({"sid":sid,"uid":user_id})
    return {"access_token":token,"token_type":"bearer","expires_at":expires.isoformat(),"user":dict(user)}

def validate_token(token:str)->dict:
    ensure_auth_tables()
    try:payload=_serializer().loads(token,max_age=30*24*60*60)
    except (BadSignature,SignatureExpired):raise HTTPException(401,"Your session expired. Please sign in again.",headers={"WWW-Authenticate":"Bearer"})
    db=connect();row=db.execute("SELECT s.id,s.user_id,s.expires_at,s.revoked,u.email,u.name,u.department,u.college FROM auth_sessions s JOIN users u ON u.id=s.user_id WHERE s.id=? AND s.user_id=?",(payload.get("sid"),payload.get("uid"))).fetchone();db.close()
    if not row or row["revoked"] or datetime.fromisoformat(row["expires_at"])<=datetime.now(timezone.utc):raise HTTPException(401,"Your session is no longer active. Please sign in again.",headers={"WWW-Authenticate":"Bearer"})
    return {"session_id":row["id"],"id":row["user_id"],"email":row["email"],"name":row["name"],"department":row["department"],"college":row["college"]}

def revoke_session(session_id:str):
    db=connect();db.execute("UPDATE auth_sessions SET revoked=1 WHERE id=?",(session_id,));db.commit();db.close()
