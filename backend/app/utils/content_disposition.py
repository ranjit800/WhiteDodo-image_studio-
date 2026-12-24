"""Content-Disposition headers that HTTP can always carry.

Header values are sent as Latin-1, so a file name people chose ("...YN—03.jpg", Bengali
text) put straight into `filename="..."` crashed the response with a 500 - an <img>
then showed "Image unavailable". A plain-ASCII name keeps exactly the header it always
had; any other name gets an ASCII `filename` for old clients plus `filename*`
(RFC 6266 / RFC 5987) carrying the exact name, which browsers use when saving.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote

from bson import ObjectId

from app.utils.datetimes import as_utc

_IMAGE_EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/tiff": "tiff",
    "image/avif": "avif",
    "image/heic": "heic",
}
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _is_plain(name: str) -> bool:
    return bool(name) and name.isascii() and name.isprintable() and not set(name) & {'"', "\\"}


def ascii_file_name(name: str, default: str = "download") -> str:
    """`name` with only characters every client reads in a header: accents dropped,
    anything else outside printable ASCII (and quotes, backslashes) turned into "_"."""
    kept = "".join(
        character if " " <= character <= "~" and character not in '"\\' else "_"
        for character in unicodedata.normalize("NFKD", name or "")
        if not unicodedata.combining(character)
    )
    kept = re.sub(r"_{2,}", "_", kept).strip(" ._")
    path = PurePosixPath(kept)
    if not re.search(r"[A-Za-z0-9]", path.stem):
        suffix = path.suffix if re.fullmatch(r"\.[A-Za-z0-9]{1,8}", path.suffix) else ""
        return f"{default}{suffix}"
    return kept


def content_disposition(disposition: str, filename: str, *, ascii_name: str | None = None) -> str:
    """`inline`/`attachment` header for `filename`. `ascii_name` is the plain name to
    offer old clients when `filename` itself isn't plain ASCII."""
    if _is_plain(filename):
        return f'{disposition}; filename="{filename}"'
    fallback = ascii_file_name(ascii_name or filename)
    return f"{disposition}; filename=\"{fallback}\"; filename*=UTF-8''{quote(filename, safe='')}"


def _image_extension(image: Mapping[str, Any]) -> str:
    mime_type = str(image.get("mimeType") or "").split(";", 1)[0].strip().lower()
    if mime_type in _IMAGE_EXTENSIONS:
        return _IMAGE_EXTENSIONS[mime_type]
    suffix = PurePosixPath(str(image.get("fileName") or "")).suffix.lower().lstrip(".")
    return suffix if re.fullmatch(r"[a-z0-9]{1,8}", suffix) else "bin"


def input_image_name(image: Mapping[str, Any]) -> str:
    """`IMG-YYYYMMDD-HHMMSS-<id>.<ext>`, a plain-ASCII name for an input image built from
    its own record (UTC creation time, the end of its id, its real format), so the same
    image always gets the same name."""
    image_id = image.get("_id")
    created_at = image.get("createdAt")
    if isinstance(created_at, datetime):
        moment = as_utc(created_at)
    elif isinstance(image_id, ObjectId):
        moment = image_id.generation_time
    else:
        moment = _EPOCH
    unique = str(image_id or "")[-8:] or "00000000"
    return f"IMG-{moment:%Y%m%d-%H%M%S}-{unique}.{_image_extension(image)}"
