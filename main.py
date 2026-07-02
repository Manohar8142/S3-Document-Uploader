"""
Document Uploader API
=====================
A FastAPI application that accepts PDF / Text documents, extracts their
content, and pushes them to AWS S3 **only if the document has content**.

Endpoints
---------
GET  /health     -> liveness check
GET  /documents  -> list all uploaded documents
POST /upload     -> upload a PDF or TXT file

Run with:
    uvicorn main:app --reload
"""

from fastapi import FastAPI, UploadFile, File, HTTPException

from services.extractor import extract_content
from services.s3_client import upload_document, list_documents

app = FastAPI(
    title="Document Uploader API",
    description="Push PDF/Text documents to AWS S3 (only when they have content).",
    version="1.0.0",
)

# Only these file extensions are accepted by the POST /upload endpoint.
ALLOWED_EXTENSIONS = {".pdf", ".txt"}


@app.get("/health")
def health_check():
    """Simple liveness check — useful for deployment probes/demos."""
    return {"status": "ok"}


@app.get("/documents")
def get_documents():
    """
    List all uploaded documents.

    Currently reads from local storage (./uploads).
    When AWS is enabled, this will list objects from the S3 bucket instead.
    """
    documents = list_documents()
    return {"count": len(documents), "documents": documents}


@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    """
    Upload a PDF or TXT document.

    Steps:
    1. Validate the file extension (.pdf / .txt only).
    2. Extract the text content from the file.
    3. If the content is EMPTY (e.g. a scanned/image-only PDF),
       reject with 400 — nothing is pushed to storage.
    4. If content exists, push the original file to storage
       (local ./uploads for now; S3 once AWS is enabled).
    5. Return the length of the extracted content.
    """
    # --- 1. Validate extension -------------------------------------------
    filename = file.filename or ""
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{extension}'. Only .pdf and .txt are allowed.",
        )

    # --- 2. Read bytes and extract content -------------------------------
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty (0 bytes).")

    try:
        content = extract_content(file_bytes, extension)
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Could not extract content from '{filename}': {exc}",
        )

    # --- 3. Empty-content gate: do NOT push if there is no content -------
    if not content.strip():
        raise HTTPException(
            status_code=400,
            detail=f"'{filename}' has no extractable content — not pushing to storage.",
        )

    # --- 4. Push to storage (local now / S3 when enabled) ----------------
    storage_key = upload_document(file_bytes, filename)

    # --- 5. Respond with the content length ------------------------------
    return {
        "filename": filename,
        "content_length": len(content),
        "storage_key": storage_key,
        "storage": "local",  # will become "s3" once AWS is enabled
        "status": "uploaded",
    }
