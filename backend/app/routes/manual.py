import os, re
from datetime import date
from fastapi import APIRouter
from pydantic import BaseModel, Field
from app.models.schemas import ManualTaskInput, ManualTaskPreview

router=APIRouter(prefix="/manual",tags=["manual input"])
class NaturalInput(BaseModel): text:str=Field(min_length=3,max_length=4000)

@router.post("/preview",response_model=ManualTaskPreview)
def preview_manual_task(task:ManualTaskInput):
    return ManualTaskPreview(status="draft",persisted=False,message="Review this draft and save it when ready.",task=task)

@router.post("/parse")
def parse_natural_language(payload:NaturalInput):
    text=payload.text.strip(); lower=text.lower(); category="Placement" if any(x in lower for x in ("interview","placement","company","resume","recruit")) else "College" if any(x in lower for x in ("assignment","exam","class","lecture","college","course")) else "Personal"
    priority="High" if any(x in lower for x in ("urgent","asap","tomorrow","due")) else "Normal"
    deadline=None
    iso=re.search(r"\b(20\d{2}-\d{2}-\d{2})\b",text)
    if iso:
        try: deadline=date.fromisoformat(iso.group(1)).isoformat()
        except ValueError: pass
    if not deadline:
        months={"january":1,"february":2,"march":3,"april":4,"may":5,"june":6,"july":7,"august":8,"september":9,"october":10,"november":11,"december":12}
        match=re.search(r"\b(?:before|by|due|on)?\s*(\w+)\s+(\d{1,2})(?:st|nd|rd|th)?\b",lower)
        if match and match.group(1) in months:
            year=date.today().year; m=months[match.group(1)]; day=int(match.group(2))
            try: deadline=date(year,m,day).isoformat()
            except ValueError: pass
    title=re.sub(r"\b(before|by|due|on)\s+.*$", "", text, flags=re.I).strip(" .") or text
    task={"title":title[:200],"description":text,"category":category,"priority":priority,"deadline":deadline,"notes":""}; parser="rules"
    if os.getenv("OPENAI_API_KEY"):
        try:
            from app.agents.llm import extract_task
            task=extract_task(text) or task; parser="openai"
        except Exception:
            parser="rules_fallback"
    return {"task":task,"parser":parser,"ai_configured":bool(os.getenv("OPENAI_API_KEY")),"needs_review":True,"missing":[x for x,v in (("deadline",task.get("deadline")),) if not v]}
