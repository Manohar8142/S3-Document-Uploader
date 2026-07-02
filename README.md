# Document Uploader API

A FastAPI application that accepts **PDF** and **Text** documents, extracts their content, and pushes them to storage — **only if the document actually has content**. Empty documents (e.g. scanned/image-only PDFs with no extractable text) are rejected and never stored.

> **AWS status:** The S3 integration is fully written but **commented out** in [`services/s3_client.py`](services/s3_client.py) so the app runs without an AWS account. Files are saved to a local `uploads/` folder for now. See [Enabling AWS S3](#enabling-aws-s3) below.

---

## Project Structure

```
document-uploader/
├── main.py                  # FastAPI app + the 3 API routes
├── services/
│   ├── extractor.py         # PDF/TXT text extraction (pypdf / UTF-8 decode)
│   └── s3_client.py         # Storage: local fallback (active) + S3 code (commented)
├── uploads/                 # Local storage folder (auto-created, git-ignored)
├── tests/
│   ├── conftest.py          # Fixtures: TestClient + in-memory test PDFs
│   └── test_api.py          # 11 tests covering all endpoints & error paths
├── requirements.txt
├── .env.example             # Template for AWS credentials
└── .gitignore
```

## How It Works

```
POST /upload
   │
   ├─ 1. Validate extension (.pdf / .txt only)      → 400 if anything else
   ├─ 2. Extract text content
   │       PDF  → pypdf, page by page
   │       TXT  → UTF-8 decode
   ├─ 3. EMPTY-CONTENT GATE
   │       content is empty/whitespace?             → 400, NOT pushed to storage
   ├─ 4. Push original file to storage
   │       (local uploads/ now, S3 when enabled)
   └─ 5. Respond with len(content)
```

---

## Setup & Run

```bash
cd D:\document-uploader

# 1. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the server
uvicorn main:app --reload
```

The API is now at **http://127.0.0.1:8000** — interactive Swagger docs at **http://127.0.0.1:8000/docs**.

---

## API Reference

### `GET /health`

Liveness check.

**Response `200`:**
```json
{ "status": "ok" }
```

### `POST /upload`

Upload a PDF or TXT document. Body is `multipart/form-data` with one field named `file`.

**cURL example:**
```bash
curl -X POST http://127.0.0.1:8000/upload -F "file=@resume.pdf"
```

**Success `200`:**
```json
{
  "filename": "resume.pdf",
  "content_length": 4523,
  "storage_key": "documents/a1b2c3d4_resume.pdf",
  "storage": "local",
  "status": "uploaded"
}
```
`content_length` is the length of the **extracted text**, not the file size.

**Error responses:**

| Status | When | Detail message |
|--------|------|----------------|
| `400` | Wrong file type | `Unsupported file type '.docx'. Only .pdf and .txt are allowed.` |
| `400` | File is 0 bytes | `Uploaded file is empty (0 bytes).` |
| `400` | **No extractable content** (e.g. scanned PDF) | `'scan.pdf' has no extractable content — not pushing to storage.` |
| `422` | Corrupted/unreadable file | `Could not extract content from 'x.pdf': ...` |

### `GET /documents`

List all stored documents.

**Response `200`:**
```json
{
  "count": 1,
  "documents": [
    {
      "key": "documents/a1b2c3d4_resume.pdf",
      "size_bytes": 88211,
      "last_modified": "2026-07-03T10:15:00+00:00"
    }
  ]
}
```

---

## Running the Tests

```bash
cd D:\document-uploader
.venv\Scripts\activate
pytest -v
```

The suite ([tests/test_api.py](tests/test_api.py)) covers:

- `GET /health` and `GET /documents` (empty + after uploads)
- Successful upload of a `.txt` and a `.pdf` with content
- **Blank PDF rejected and NOT stored** (the empty-content gate)
- Whitespace-only text file rejected
- 0-byte file rejected
- Unsupported extension (`.docx`) rejected
- Corrupted PDF rejected with `422`
- Re-uploading the same filename produces unique storage keys

Tests redirect storage to a temporary directory (see `conftest.py`), so they never touch the real `uploads/` folder. Test PDFs are generated in memory — no binary fixtures needed.

> **Troubleshooting:** if you see log lines like `"WebSocket /workflows/ws" 403` when running the server, that is *another* application on your machine trying to connect to port 8000 — not an error in this app. Run on a free port instead: `uvicorn main:app --reload --port 8001`.

---

## Enabling AWS S3

The complete boto3 code already exists in [`services/s3_client.py`](services/s3_client.py) — it just needs uncommenting.

1. Create an **S3 bucket** in the AWS console (free tier covers this).
2. Create an IAM user with `s3:PutObject` + `s3:ListBucket` permissions and generate access keys.
3. Copy `.env.example` → `.env` and fill in the four values.
4. In `services/s3_client.py`:
   - Uncomment the **"AWS S3 IMPLEMENTATION"** block at the top.
   - In `upload_document()`, replace the local-save lines with `_s3_upload(file_bytes, key)` (marked with an `# AWS:` comment).
   - In `list_documents()`, replace the body with `return _s3_list()` (also marked).
5. Optionally change `"storage": "local"` to `"storage": "s3"` in `main.py`.

Nothing else changes — `main.py` calls the same two functions either way.

## Design Decisions

- **Empty-content gate** — the core requirement: a PDF is only pushed if `content.strip()` is non-empty. Scanned PDFs typically extract to `""` and are rejected with a clear 400.
- **UUID-prefixed keys** — `documents/<8-char-uuid>_<filename>` prevents a re-upload of the same filename from overwriting the earlier document. The same scheme carries over to S3 keys.
- **Storage behind an interface** — `main.py` only knows `upload_document()` and `list_documents()`; swapping local disk for S3 touches a single file.
- **Original file is stored**, while `content_length` reports the extracted text length (they are different things — an 88 KB PDF may contain 4.5 KB of text).
