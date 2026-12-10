from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routes import approvals, auth, calendar, email, manual, oauth, pdf, tasks, workspace
from app.services.auth_service import validate_token

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for route_module in (auth, manual, tasks, pdf, email, approvals, calendar, oauth, workspace):
    app.include_router(route_module.router, prefix=settings.api_prefix)

PUBLIC_PATHS={"/health","/api/auth/register","/api/auth/login","/api/oauth/callback","/docs","/openapi.json","/redoc"}
@app.middleware("http")
async def require_workspace_session(request:Request,call_next):
    if request.method=="OPTIONS" or request.url.path in PUBLIC_PATHS:
        return await call_next(request)
    authorization=request.headers.get("Authorization","")
    if not authorization.startswith("Bearer "):
        return JSONResponse({"detail":"Sign in to access this workspace."},status_code=401,headers={"WWW-Authenticate":"Bearer"})
    try:request.state.user=validate_token(authorization[7:])
    except Exception as exc:
        from fastapi import HTTPException
        if isinstance(exc,HTTPException):return JSONResponse({"detail":exc.detail},status_code=exc.status_code,headers=exc.headers)
        raise
    return await call_next(request)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
