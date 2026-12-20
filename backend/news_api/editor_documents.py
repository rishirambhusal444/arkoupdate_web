"""Private evidence for editor applications. No uploads go to the public media folder."""
import json
import os
from io import BytesIO
from pathlib import Path
from threading import Lock

from cryptography.fernet import Fernet
from fastapi import HTTPException
from PIL import Image

LIMIT = 5 * 1024 * 1024
_pdf_lock = Lock()


def vault(folder):
    override = os.getenv("ARKO_EVIDENCE_KEY")
    if override:
        return Fernet(override.encode())
    path = Path(folder) / "editor.key"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd, "wb") as f:
            f.write(Fernet.generate_key())
    return Fernet(path.read_bytes())


def validate_upload(file, allow_pdf=False):
    if not file:
        raise HTTPException(422, "Missing upload")
    blob = file.file.read(LIMIT+1)
    if len(blob) > LIMIT:
        raise HTTPException(413, "Maximum file size is 5 MB")
    try:
        if allow_pdf and blob.startswith(b"%PDF-"):
            import pypdfium2 as pdf
            with _pdf_lock, pdf.PdfDocument(blob) as doc:
                if len(doc) < 1:
                    raise ValueError()
            return "application/pdf", blob
        with Image.open(BytesIO(blob), formats=["JPEG", "PNG"]) as img:
            if img.width * img.height > 25000000 or getattr(img, "is_animated", False):
                raise ValueError()
            img.load()
            return Image.MIME[img.format], blob
    except Exception as exc:
        raise HTTPException(422, "Invalid or unsupported document") from exc


def seal(folder, address, photo, purpose, agreement):
    address, purpose = address.strip(), purpose.strip()
    if not (3 <= len(address) <= 240 and 3 <= len(purpose) <= 1000):
        raise HTTPException(422, "Enter address and purpose")
    photo_type, image = validate_upload(photo, allow_pdf=True)
    receipt = json.dumps(agreement, ensure_ascii=False).encode("utf8")
    cipher = vault(folder)
    info = dict(address=address, purpose=purpose, citizenship="",
                photo_type=photo_type, agreement_type="application/json", accepted_at=agreement["accepted_at"],
                terms_version=agreement["version"])
    return dict(details=cipher.encrypt(json.dumps(info).encode()),
                photo=cipher.encrypt(image), agreement=cipher.encrypt(receipt))

