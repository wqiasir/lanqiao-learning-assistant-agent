# -*- coding: utf-8 -*-
"""临时学习资料上传：校验并提取 PDF 正文，不在服务端保存文件。"""
from fastapi import APIRouter, File, HTTPException, UploadFile
from pypdf import PdfReader

from app.api.deps import ok

router = APIRouter(prefix="/api/files", tags=["files"])
MAX_PDF_BYTES = 10 * 1024 * 1024
MAX_TEXT_CHARACTERS = 50_000


@router.post("/pdf")
async def upload_pdf(file: UploadFile = File(...)):
    if file.content_type not in ("application/pdf", "application/octet-stream") and not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅支持 PDF 文件")
    content = await file.read(MAX_PDF_BYTES + 1)
    await file.close()
    if len(content) > MAX_PDF_BYTES:
        raise HTTPException(status_code=400, detail="PDF 文件不能超过 10 MB")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="文件内容不是有效的 PDF")
    try:
        from io import BytesIO
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted:
            raise HTTPException(status_code=400, detail="暂不支持加密 PDF")
        pages = []
        characters = 0
        for page in reader.pages:
            text = page.extract_text() or ""
            remaining = MAX_TEXT_CHARACTERS - characters
            if remaining <= 0:
                break
            pages.append(text[:remaining])
            characters += len(text[:remaining])
        text = "\n\n".join(pages).strip()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail="PDF 解析失败，请确认文件未损坏") from exc
    if not text:
        raise HTTPException(status_code=400, detail="未提取到文字，扫描版 PDF 请先进行 OCR")
    return ok({"filename": file.filename or "学习资料.pdf", "pages": len(reader.pages), "characters": len(text), "text": text, "truncated": len(text) >= MAX_TEXT_CHARACTERS})
