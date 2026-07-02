"""
Shared pytest fixtures.

- `client`: FastAPI TestClient with storage redirected to a temp folder,
  so tests never write into the real ./uploads directory.
- `pdf_with_text` / `blank_pdf`: raw bytes of test PDFs built in memory.
"""

import io

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from main import app
from services import s3_client


@pytest.fixture
def client(tmp_path, monkeypatch):
    """TestClient whose uploads go to a per-test temporary directory."""
    monkeypatch.setattr(s3_client, "UPLOAD_DIR", tmp_path)
    return TestClient(app)


@pytest.fixture
def blank_pdf() -> bytes:
    """A one-page PDF with NO text — simulates a scanned/image-only PDF."""
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


@pytest.fixture
def pdf_with_text() -> bytes:
    """A minimal valid PDF containing the text 'Hello from a real PDF'."""
    content_stream = b"BT /F1 24 Tf 72 700 Td (Hello from a real PDF) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(content_stream)).encode() + b" >>\nstream\n"
        + content_stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref_pos = len(pdf)
    pdf += b"xref\n0 " + str(len(objects) + 1).encode() + b"\n"
    pdf += b"0000000000 65535 f \n"
    for off in offsets:
        pdf += f"{off:010d} 00000 n \n".encode()
    pdf += (
        b"trailer\n<< /Size " + str(len(objects) + 1).encode()
        + b" /Root 1 0 R >>\nstartxref\n" + str(xref_pos).encode()
        + b"\n%%EOF\n"
    )
    return pdf
