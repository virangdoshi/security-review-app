"""Upload validation helpers (size, extension, optional virus-scan hook)."""

from __future__ import annotations

import logging
import os

from fastapi import HTTPException, UploadFile

from app.config import get_settings

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS: set[str] = {
    ".pdf",
    ".md",
    ".markdown",
    ".txt",
    ".text",
    ".doc",
    ".docx",
}
BLOCKED_EXTENSIONS: set[str] = {
    ".exe",
    ".bat",
    ".cmd",
    ".sh",
    ".ps1",
    ".dll",
    ".so",
    ".msi",
    ".js",
    ".vbs",
}


async def read_upload_bounded(file: UploadFile) -> bytes:
    """Read upload content enforcing MAX_FILE_SIZE and extension policy."""
    settings = get_settings()
    filename = file.filename or ""
    ext = os.path.splitext(filename)[1].lower()
    if ext in BLOCKED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"File type not allowed: {ext}")
    if not ext or ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported or missing file extension. Allowed: "
            + ", ".join(sorted(ALLOWED_EXTENSIONS)),
        )

    max_size = settings.max_file_size
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 64)
        if not chunk:
            break
        total += len(chunk)
        if total > max_size:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds maximum size of {max_size} bytes",
            )
        chunks.append(chunk)
    data = b"".join(chunks)

    if settings.enable_virus_scan:
        ok, reason = await virus_scan_hook(filename, data)
        if not ok:
            raise HTTPException(status_code=400, detail=reason or "File failed virus scan")

    return data


async def virus_scan_hook(filename: str, content: bytes) -> tuple[bool, str | None]:
    """Optional virus-scan hook.

    Enable with ENABLE_VIRUS_SCAN=true and replace this stub with ClamAV /
    a cloud scanner. Default implementation only rejects empty payloads.
    """
    if not content:
        return False, "Empty file rejected"
    # Placeholder: integrate clamav or vendor SDK here.
    logger.debug("virus_scan_hook pass-through for %s (%s bytes)", filename, len(content))
    return True, None
