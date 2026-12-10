import re
from datetime import datetime,timezone
from fastapi import APIRouter,HTTPException,Request
from pydantic import BaseModel,EmailStr,Field,field_validator
from app.services.store import connect
from app.services.auth_service import create_user_session,ensure_auth_tables,hash_password,verify_password,revoke_session

router=APIRouter(prefix="/auth",tags=["authentication"])
class RegisterInput(BaseModel):
    name:str=Field(min_length=2,max_length=100)
    email:EmailStr
    password:str=Field(min_length=10,max_length=128)
    department:str=Field(min_length=2,max_length=120)
    college:str=Field(min_length=2,max_length=160)
    @field_validator("password")
    @classmethod
    def require_password_variety(cls,value):
        if not re.search(r"[A-Za-z]",value) or not re.search(r"\d",value):raise ValueError("Use at least one letter and one number")
        return value
class LoginInput(BaseModel):email:str=Field(min_length=1,max_length=160);password:str=Field(min_length=1,max_length=128);remember_me:bool=False

@router.post("/register")
def register(payload:RegisterInput):
    ensure_auth_tables();email=str(payload.email).lower();db=connect()
    if db.execute("SELECT 1 FROM users LIMIT 1").fetchone():db.close();raise HTTPException(409,"This student workspace is already registered. Sign in instead.")
    ident=__import__('uuid').uuid4().hex;now=datetime.now(timezone.utc).isoformat()
    try:db.execute("INSERT INTO users(id,email,name,password_hash,department,college,created_at) VALUES(?,?,?,?,?,?,?)",(ident,email,payload.name.strip(),hash_password(payload.password),payload.department.strip(),payload.college.strip(),now));db.commit()
    except Exception:db.close();raise HTTPException(409,"An account with this email already exists.")
    db.close();return {"registered":True,"detail":"Account created. Please log in to continue."}

@router.post("/login")
def login(payload:LoginInput):
    ensure_auth_tables();identifier=payload.email.strip().casefold();db=connect();user=db.execute("SELECT id,password_hash FROM users WHERE lower(email)=? OR lower(name)=?",(identifier,identifier)).fetchone();db.close()
    if not user or not verify_password(payload.password,user["password_hash"]):raise HTTPException(401,"Email or password is incorrect.",headers={"WWW-Authenticate":"Bearer"})
    return create_user_session(user["id"],remember=payload.remember_me)

@router.get("/me")
def me(request:Request):return {"user":request.state.user}

@router.post("/logout")
def logout(request:Request):revoke_session(request.state.user["session_id"]);return {"logged_out":True}
