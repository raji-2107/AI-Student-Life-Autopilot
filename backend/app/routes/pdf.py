import io, re
from fastapi import APIRouter, UploadFile, File, HTTPException
from app.safety.validation import validate_external_text
from app.routes.manual import NaturalInput, parse_natural_language

router=APIRouter(prefix="/pdf",tags=["PDF intake"])
MAX_BYTES=15*1024*1024
@router.get("/status")
def pdf_status():
    try:import paddleocr; ocr="available"
    except ImportError:ocr="install backend/requirements-ocr.txt to enable"
    except Exception:ocr="OCR dependency error; check requirements-ocr.txt installation"
    return {"status":"ready","max_size_bytes":MAX_BYTES,"text_extractor":"PyMuPDF","ocr":ocr}

@router.post("/upload")
async def upload_pdf(file:UploadFile=File(...)):
    if file.content_type!="application/pdf" and not (file.filename or "").lower().endswith(".pdf"): raise HTTPException(415,"Upload a PDF file")
    data=await file.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES: raise HTTPException(413,"PDF must be 15 MB or smaller")
    if not data.startswith(b"%PDF-"): raise HTTPException(400,"File does not contain a valid PDF header")
    try:
        from app.services.pdf_service import extract_text
        text,pages=extract_text(data)
    except ImportError: raise HTTPException(503,"PDF extraction requires PyMuPDF. Install backend requirements.")
    except Exception as exc: raise HTTPException(400,f"Could not read PDF: {str(exc)[:180]}")
    try:text=validate_external_text(text)
    except ValueError as exc:raise HTTPException(413,str(exc))
    method="PyMuPDF"
    if not text.strip():
        try:
            from app.services.pdf_service import extract_scanned_text
            text=extract_scanned_text(data); method="PyMuPDF + PaddleOCR"
        except ImportError:return {"status":"no_text","filename":file.filename,"pages":pages,"text":"","suggestions":[],"detail":"No selectable text found. Install backend/requirements-ocr.txt to enable scanned PDF OCR."}
        except Exception as exc:raise HTTPException(503,f"Scanned PDF OCR failed: {str(exc)[:160]}")
    if not text.strip(): return {"status":"no_text","filename":file.filename,"pages":pages,"text":"","suggestions":[],"detail":"OCR ran but did not recognize text."}
    lines=[re.sub(r"\s+"," ",line).strip() for line in text.splitlines() if line.strip()]
    title=next((line for line in lines if len(line)>5),file.filename or "PDF task")
    candidates=[]
    for line in lines:
        if re.search(r"\b(due|deadline|submit|submission|by)\b",line,re.I):
            parsed=parse_natural_language(NaturalInput(text=line))['task']; parsed['title']=title[:200]; parsed['description']=line[:1500]; candidates.append(parsed)
    if not candidates:
        try:
            from app.agents.llm import extract_task
            draft=extract_task(text[:8000])
            if draft:candidates.append(draft)
        except Exception:pass
    dates=re.findall(r"\b(?:\d{4}-\d{2}-\d{2}|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2}(?:,?\s+20\d{2})?)\b",text,re.I)
    companies=[line for line in lines if re.search(r"\b(company|employer|organisation|organization):",line,re.I)]
    eligibility=[line for line in lines if re.search(r"\b(eligib|cgpa|gpa|minimum marks|backlog)\b",line,re.I)]
    venues=[line for line in lines if re.search(r"\b(venue|location|address):",line,re.I)]
    details={"dates":dates,"companies":companies,"eligibility":eligibility,"venues":venues}
    details["missing"]=[key for key in ("dates","companies","eligibility","venues") if not details[key]]
    profile_db=__import__('app.services.store',fromlist=['connect']).connect(); profile_row=profile_db.execute("SELECT data FROM profile WHERE id=1").fetchone(); profile_db.close()
    profile=__import__('json').loads(profile_row[0]) if profile_row else {}
    thresholds=[]
    for line in eligibility:
        match=re.search(r"(?:minimum|min\.?|at least)?\s*(?:cgpa|gpa)\s*(?:of|:)?\s*(\d+(?:\.\d+)?)",line,re.I)
        if match:thresholds.append(float(match.group(1)))
    try:student_gpa=float(profile.get("gpa")) if profile.get("gpa") not in (None,"") else None
    except (TypeError,ValueError):student_gpa=None
    details["eligibility_check"]={"status":"unknown","reason":"Student GPA or a clear cutoff was not found; eligibility cannot be confirmed."}
    if thresholds and student_gpa is not None:details["eligibility_check"]={"status":"meets_known_gpa_cutoff" if student_gpa>=max(thresholds) else "below_known_gpa_cutoff","student_gpa":student_gpa,"cutoff":max(thresholds),"reason":"This compares GPA only. Other eligibility rules were not evaluated."}
    return {"status":"extracted","filename":file.filename,"pages":pages,"method":method,"text":text[:30000],"suggestions":candidates,"details":details,"requires_review":True,"ai_configured":bool(__import__('os').getenv("OPENAI_API_KEY"))}
