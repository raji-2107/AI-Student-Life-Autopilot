"""Selectable text and optional PaddleOCR extraction for scanned documents."""
import io
import pymupdf as fitz

def extract_text(file_bytes: bytes) -> tuple[str,int]:
    doc=fitz.open(stream=file_bytes,filetype="pdf")
    try:return "\n".join(page.get_text() for page in doc),len(doc)
    finally:doc.close()

def extract_scanned_text(file_bytes:bytes)->str:
    from paddleocr import PaddleOCR
    import numpy as np
    from PIL import Image
    doc=fitz.open(stream=file_bytes,filetype="pdf"); engine=PaddleOCR(use_angle_cls=True,lang="en",show_log=False); texts=[]
    try:
        for page in doc:
            pix=page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False); image=np.array(Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB"))
            result=engine.ocr(image,cls=True)
            for group in result or []:
                for item in group or []:
                    try:texts.append(str(item[1][0]))
                    except (IndexError,TypeError):pass
        return "\n".join(texts)
    finally:doc.close()
