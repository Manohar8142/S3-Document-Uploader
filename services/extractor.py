"""
Content extraction service.

Extracts plain text from the supported document types:
  - .pdf  -> pypdf, text is pulled page by page
  - .txt  -> bytes decoded as UTF-8

The extracted text is what the API uses to decide whether a document
"has content" (empty PDFs are rejected) and to report content_length.
"""

import io

from pypdf import PdfReader


def extract_content(file_bytes: bytes, extension: str) -> str:
    """
    Extract text from a document.

    Args:
        file_bytes: Raw bytes of the uploaded file.
        extension:  Lowercased file extension including the dot
                    (".pdf" or ".txt").

    Returns:
        The extracted text. May be an empty string — e.g. a scanned
        (image-only) PDF has pages but no extractable text. The caller
        decides what to do with empty content.

    Raises:
        ValueError: if the extension is not supported.
        Exception:  pypdf may raise on corrupted/encrypted PDFs;
                    UnicodeDecodeError on non-UTF-8 text files.
    """
    if extension == ".pdf":
        return _extract_pdf(file_bytes)
    if extension == ".txt":
        return _extract_txt(file_bytes)
    raise ValueError(f"Unsupported extension: {extension}")


def _extract_pdf(file_bytes: bytes) -> str:
    """Pull text from every page of the PDF and join with newlines."""
    reader = PdfReader(io.BytesIO(file_bytes))
    pages_text = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages_text)


def _extract_txt(file_bytes: bytes) -> str:
    """Decode text file bytes as UTF-8 (BOM-tolerant)."""
    return file_bytes.decode("utf-8-sig")
