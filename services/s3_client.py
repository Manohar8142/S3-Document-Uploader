"""
Storage service — AWS S3 (currently disabled) with a local fallback.

CURRENT STATE
-------------
All AWS/boto3 code below is fully written but COMMENTED OUT so the app
runs without an AWS account. Files are saved to a local ./uploads folder
instead, so the whole API can be tested end-to-end right now.

HOW TO ENABLE AWS S3 LATER
--------------------------
1. pip install boto3 python-dotenv   (already listed in requirements.txt)
2. Create an S3 bucket in the AWS console.
3. Copy .env.example to .env and fill in your credentials + bucket name.
4. In this file:
     - uncomment the "AWS S3 IMPLEMENTATION" block,
     - inside upload_document() / list_documents(), swap the local calls
       for the S3 calls (marked with "AWS:" comments).
5. In main.py the response field "storage" can be changed to "s3".
"""

import uuid
from datetime import datetime, timezone
from pathlib import Path

# =====================================================================
# AWS S3 IMPLEMENTATION (uncomment when you have AWS credentials)
# =====================================================================
# import os
#
# import boto3
# from dotenv import load_dotenv
#
# load_dotenv()  # reads AWS keys + bucket name from the .env file
#
# S3_BUCKET = os.getenv("S3_BUCKET_NAME")
#
# # boto3 automatically picks up AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY
# # / AWS_DEFAULT_REGION from environment variables loaded above.
# s3 = boto3.client("s3")
#
#
# def _s3_upload(file_bytes: bytes, key: str) -> None:
#     """Push the raw file bytes to the S3 bucket under the given key."""
#     s3.put_object(Bucket=S3_BUCKET, Key=key, Body=file_bytes)
#
#
# def _s3_list() -> list[dict]:
#     """List every object in the bucket (name, size, last modified)."""
#     response = s3.list_objects_v2(Bucket=S3_BUCKET, Prefix="documents/")
#     return [
#         {
#             "key": obj["Key"],
#             "size_bytes": obj["Size"],
#             "last_modified": obj["LastModified"].isoformat(),
#         }
#         for obj in response.get("Contents", [])
#     ]
# =====================================================================


# ---------------------------------------------------------------------
# LOCAL FALLBACK (active now) — mimics the S3 behaviour on disk
# ---------------------------------------------------------------------
UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


def upload_document(file_bytes: bytes, filename: str) -> str:
    """
    Store a document and return its storage key.

    The key is prefixed with a short UUID so uploading the same filename
    twice never overwrites the earlier document — same scheme S3 will use.
    """
    key = f"documents/{uuid.uuid4().hex[:8]}_{filename}"

    # AWS: replace the two lines below with ->  _s3_upload(file_bytes, key)
    local_path = UPLOAD_DIR / key.replace("documents/", "")
    local_path.write_bytes(file_bytes)

    return key


def list_documents() -> list[dict]:
    """Return metadata (key, size, last modified) for every stored document."""
    # AWS: replace the body below with ->  return _s3_list()
    documents = []
    for path in sorted(UPLOAD_DIR.iterdir()):
        if path.is_file():
            stat = path.stat()
            documents.append(
                {
                    "key": f"documents/{path.name}",
                    "size_bytes": stat.st_size,
                    "last_modified": datetime.fromtimestamp(
                        stat.st_mtime, tz=timezone.utc
                    ).isoformat(),
                }
            )
    return documents
