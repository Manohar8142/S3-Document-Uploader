"""
API tests for the Document Uploader.

Run from the project root with:
    pytest -v
"""


# ---------------------------------------------------------------------
# GET /health
# ---------------------------------------------------------------------
def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# ---------------------------------------------------------------------
# POST /upload — happy paths
# ---------------------------------------------------------------------
def test_upload_txt_with_content(client):
    text = b"Hello, this is a sample text document."
    response = client.post(
        "/upload", files={"file": ("sample.txt", text, "text/plain")}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["filename"] == "sample.txt"
    assert body["content_length"] == len(text)
    assert body["status"] == "uploaded"
    assert body["storage_key"].startswith("documents/")
    assert body["storage_key"].endswith("_sample.txt")


def test_upload_pdf_with_content(client, pdf_with_text):
    response = client.post(
        "/upload", files={"file": ("doc.pdf", pdf_with_text, "application/pdf")}
    )
    assert response.status_code == 200
    body = response.json()
    # "Hello from a real PDF" is 21 characters
    assert body["content_length"] == 21
    assert body["status"] == "uploaded"


def test_upload_same_filename_twice_gets_unique_keys(client):
    files = {"file": ("dup.txt", b"same name, different keys", "text/plain")}
    key1 = client.post("/upload", files=files).json()["storage_key"]
    key2 = client.post("/upload", files=files).json()["storage_key"]
    assert key1 != key2  # UUID prefix prevents overwriting


# ---------------------------------------------------------------------
# POST /upload — rejection paths (nothing must be stored)
# ---------------------------------------------------------------------
def test_upload_blank_pdf_rejected(client, blank_pdf):
    """THE core requirement: a PDF with no extractable text is NOT pushed."""
    response = client.post(
        "/upload", files={"file": ("scan.pdf", blank_pdf, "application/pdf")}
    )
    assert response.status_code == 400
    assert "no extractable content" in response.json()["detail"]
    # nothing was stored
    assert client.get("/documents").json()["count"] == 0


def test_upload_whitespace_only_txt_rejected(client):
    response = client.post(
        "/upload", files={"file": ("blank.txt", b"   \n\t  \n", "text/plain")}
    )
    assert response.status_code == 400
    assert "no extractable content" in response.json()["detail"]


def test_upload_zero_byte_file_rejected(client):
    response = client.post(
        "/upload", files={"file": ("empty.txt", b"", "text/plain")}
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_upload_unsupported_extension_rejected(client):
    response = client.post(
        "/upload", files={"file": ("report.docx", b"fake content", "application/octet-stream")}
    )
    assert response.status_code == 400
    assert "Unsupported file type" in response.json()["detail"]


def test_upload_corrupted_pdf_rejected(client):
    """Bytes that claim to be a PDF but aren't parseable -> 422."""
    response = client.post(
        "/upload", files={"file": ("broken.pdf", b"not a real pdf at all", "application/pdf")}
    )
    assert response.status_code == 422
    assert "Could not extract content" in response.json()["detail"]


# ---------------------------------------------------------------------
# GET /documents
# ---------------------------------------------------------------------
def test_documents_empty_initially(client):
    response = client.get("/documents")
    assert response.status_code == 200
    assert response.json() == {"count": 0, "documents": []}


def test_documents_lists_uploaded_files(client, pdf_with_text):
    client.post("/upload", files={"file": ("a.txt", b"first doc", "text/plain")})
    client.post("/upload", files={"file": ("b.pdf", pdf_with_text, "application/pdf")})

    body = client.get("/documents").json()
    assert body["count"] == 2
    keys = [doc["key"] for doc in body["documents"]]
    assert any(k.endswith("_a.txt") for k in keys)
    assert any(k.endswith("_b.pdf") for k in keys)
    for doc in body["documents"]:
        assert doc["size_bytes"] > 0
        assert "last_modified" in doc
