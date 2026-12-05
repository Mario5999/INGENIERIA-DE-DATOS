import io
import os
import re
import tempfile
import unicodedata
import zipfile
from pathlib import Path, PureWindowsPath
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile

MAX_FILE_BYTES = 10_000_000
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".pptx", ".txt", ".md", ".zip", ".png", ".jpg"}
MIME_BY_EXTENSION = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".zip": "application/zip",
    ".png": "image/png",
    ".jpg": "image/jpeg",
}


def _sniff_mime(content: bytes, extension: str) -> str:
    if extension == ".pdf" and content.startswith(b"%PDF-"):
        return MIME_BY_EXTENSION[extension]
    if extension == ".png" and content.startswith(b"\x89PNG\r\n\x1a\n"):
        return MIME_BY_EXTENSION[extension]
    if extension == ".jpg" and content.startswith(b"\xff\xd8\xff"):
        return MIME_BY_EXTENSION[extension]
    if extension in {".docx", ".pptx", ".zip"}:
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                names = set(archive.namelist())
            if extension == ".docx" and "word/document.xml" in names:
                return MIME_BY_EXTENSION[extension]
            if extension == ".pptx" and "ppt/presentation.xml" in names:
                return MIME_BY_EXTENSION[extension]
            if extension == ".zip" and names:
                return MIME_BY_EXTENSION[extension]
        except (zipfile.BadZipFile, OSError):
            pass
    if extension in {".txt", ".md"} and b"\x00" not in content:
        try:
            content.decode("utf-8")
            return MIME_BY_EXTENSION[extension]
        except UnicodeDecodeError:
            pass
    raise HTTPException(status_code=415, detail="El contenido no coincide con la extensión permitida.")


def _sanitize_filename(filename: str) -> str:
    base = PureWindowsPath(filename.replace("/", "\\")).name
    extension = Path(base).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Extensión de archivo no permitida.")
    stem = Path(base).stem
    normalized = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode("ascii")
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", normalized).strip("._-")[:80]
    if not safe_stem:
        safe_stem = "archivo"
    return f"{safe_stem}{extension}"


async def save_upload(upload: UploadFile, course_id: UUID, resource_type: str, root: Path) -> dict:
    if resource_type not in {"materiales", "entregas"}:
        raise ValueError("Tipo de recurso no permitido.")
    safe_name = _sanitize_filename(upload.filename or "")
    content = await upload.read(MAX_FILE_BYTES + 1)
    if not content:
        raise HTTPException(status_code=422, detail="El archivo está vacío.")
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="El archivo supera el límite de 10 MB.")

    extension = Path(safe_name).suffix
    detected_mime = _sniff_mime(content, extension)
    provided_mime = (upload.content_type or "application/octet-stream").split(";", 1)[0].lower()
    accepted_mimes = {detected_mime, "application/octet-stream"}
    if extension == ".md":
        accepted_mimes.add("text/plain")
    if provided_mime not in accepted_mimes:
        raise HTTPException(status_code=415, detail="El tipo MIME no coincide con el contenido del archivo.")

    file_id = uuid4()
    directory = (root / str(course_id) / resource_type).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    final_name = f"{file_id}_{safe_name}"
    final_path = directory / final_name
    with tempfile.NamedTemporaryFile(mode="wb", dir=directory, prefix=".pending-", delete=False) as temporary:
        temporary.write(content)
        temporary_path = Path(temporary.name)
    os.replace(temporary_path, final_path)

    return {
        "nombre_original": upload.filename or safe_name,
        "ruta_relativa": f"/uploads/{course_id}/{resource_type}/{final_name}",
        "mime_type": detected_mime,
        "peso_bytes": len(content),
        "_filesystem_path": str(final_path),
    }


def remove_saved_file(path: str | Path | None) -> None:
    if path:
        try:
            Path(path).unlink(missing_ok=True)
        except OSError:
            pass


def resolve_upload_path(relative_path: str, root: Path) -> Path:
    if not relative_path.startswith("/uploads/"):
        raise HTTPException(status_code=404, detail="Archivo no encontrado.")
    root_path = root.resolve()
    disk_path = (root_path / relative_path.removeprefix("/uploads/")).resolve()
    if not disk_path.is_relative_to(root_path):
        raise HTTPException(status_code=404, detail="Archivo no encontrado.")
    return disk_path
