"""Validated task extraction with a conservative local fallback."""
import re
from app.agents.llm import extract_task
from app.models.schemas import TaskCategory, TaskPriority
from app.safety.validation import validate_external_text

def classify(text:str)->dict:
    safe=validate_external_text(text)
    try:
        result=extract_task(safe)
        if result:return {**result,"classifier":"openai","needs_review":True}
    except Exception:
        pass
    low=safe.lower(); category=TaskCategory.PLACEMENT if any(w in low for w in ("placement","interview","recruitment","hiring")) else TaskCategory.COLLEGE if any(w in low for w in ("assignment","exam","lecture","course")) else TaskCategory.PERSONAL
    priority=TaskPriority.HIGH if any(w in low for w in ("urgent","asap","overdue")) else TaskPriority.NORMAL
    return {"title":next((line.strip()[:200] for line in safe.splitlines() if line.strip()),"Review source"),"description":safe[:4000],"category":category,"priority":priority,"deadline":None,"notes":"","classifier":"rules","needs_review":True}
