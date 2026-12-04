import hashlib
import os
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

from ..config import settings


def storage_dir() -> Path:
    p = Path(settings.pdf_storage_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


async def read_validated_pdf(file: UploadFile) -> tuple[bytes, str]:
    """Valide MIME-type, signature %PDF et taille ; retourne (contenu, sha256)."""
    if (file.content_type or "").lower() != "application/pdf":
        raise HTTPException(415, f"« {file.filename} » : type MIME application/pdf requis")
    limit = settings.max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"« {file.filename} » dépasse la limite de {settings.max_upload_mb} Mo")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(415, f"« {file.filename} » n'est pas un PDF valide")
    return data, hashlib.sha256(data).hexdigest()


def save_pdf(data: bytes) -> str:
    name = f"{uuid.uuid4()}.pdf"
    (storage_dir() / name).write_bytes(data)
    return name


def pdf_path(stored_name: str) -> Path:
    return storage_dir() / os.path.basename(stored_name)


def delete_pdf(stored_name: str) -> None:
    try:
        pdf_path(stored_name).unlink()
    except FileNotFoundError:
        pass
