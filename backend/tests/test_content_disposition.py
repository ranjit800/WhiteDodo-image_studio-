"""Content-Disposition headers built from file names people chose. HTTP headers are
Latin-1, so a raw "—" or Bengali name used to crash the response with a 500."""

from datetime import UTC, datetime
from urllib.parse import parse_qs, unquote, urlparse

import pytest
from bson import ObjectId

from app.core.config import Settings
from app.services.storage import R2Storage
from app.utils.content_disposition import content_disposition, input_image_name

UNICODE_NAMES = [
    "1083071214009-YN—03 front.jpg",
    "Cross-border Europea-YN—03.jpeg",
    "ছবি-০১.jpg",
]


def _fallback(header: str) -> str:
    return header.split('filename="', 1)[1].split('"', 1)[0]


def test_an_ascii_name_gives_the_same_header_as_before():
    assert content_disposition("inline", "front.jpg") == 'inline; filename="front.jpg"'
    assert (
        content_disposition("attachment", "Work Lot 1.zip")
        == 'attachment; filename="Work Lot 1.zip"'
    )


@pytest.mark.parametrize("name", UNICODE_NAMES)
def test_a_unicode_name_gives_a_header_http_can_carry(name):
    header = content_disposition("inline", name)

    header.encode("latin-1")  # what Starlette does; it raised UnicodeEncodeError before
    assert header.isascii()
    assert unquote(header.split("filename*=UTF-8''", 1)[1]) == name
    assert _fallback(header) and _fallback(header).isascii()


def test_the_em_dash_is_percent_encoded_for_the_browser():
    header = content_disposition("inline", "1083071214009-YN—03 front.jpg")

    assert "%E2%80%94" in header


def test_a_given_ascii_name_is_the_fallback():
    header = content_disposition("inline", "ছবি.jpg", ascii_name="IMG-20261022-101840-52ed2d66.jpg")

    assert header.startswith(
        "inline; filename=\"IMG-20261022-101840-52ed2d66.jpg\"; filename*=UTF-8''"
    )


@pytest.mark.parametrize("name", ['a"b.jpg', "a\\b.jpg", "a\r\nX-Injected: 1.jpg"])
def test_quotes_backslashes_and_line_breaks_cannot_break_the_header(name):
    header = content_disposition("attachment", name)

    assert "\r" not in header and "\n" not in header
    assert header.count('"') == 2
    assert "\\" not in _fallback(header)


def _image(image_id: str, created_at, mime_type="image/jpeg", file_name="ছবি.jpg"):
    return {
        "_id": ObjectId(image_id),
        "createdAt": created_at,
        "mimeType": mime_type,
        "fileName": file_name,
    }


def test_input_image_name_follows_the_img_convention():
    image = _image("6ad9a9bc2d75784a52ed2d66", datetime(2026, 10, 22, 10, 18, 40, tzinfo=UTC))

    assert input_image_name(image) == "IMG-20261022-101840-52ed2d66.jpg"


def test_input_image_name_is_the_same_on_every_request():
    image = _image("6ad9a9bc2d75784a52ed2d66", datetime(2026, 10, 22, 10, 18, 40))

    assert input_image_name(image) == input_image_name(dict(image))
    # A naive time from Mongo is UTC.
    assert input_image_name(image) == "IMG-20261022-101840-52ed2d66.jpg"


def test_two_images_created_in_the_same_second_get_different_names():
    moment = datetime(2026, 10, 22, 10, 18, 40, tzinfo=UTC)
    first = _image("6ad9a9bc2d75784a52ed2d66", moment)
    second = _image("6ad9a9bc2d75784a52ed2d67", moment)

    assert input_image_name(first) != input_image_name(second)


@pytest.mark.parametrize(
    ("mime_type", "file_name", "extension"),
    [
        ("image/png", "ছবি.jpg", "png"),
        ("image/webp", "x", "webp"),
        (None, "photo—1.JPEG", "jpeg"),
        (None, "no-extension", "bin"),
    ],
)
def test_input_image_name_takes_the_extension_from_the_real_format(
    mime_type, file_name, extension
):
    image = _image("6ad9a9bc2d75784a52ed2d66", datetime(2026, 10, 22, tzinfo=UTC),
                   mime_type=mime_type, file_name=file_name)

    assert input_image_name(image).endswith(f".{extension}")


def test_input_image_name_without_a_created_time_uses_the_id_time():
    image_id = ObjectId("6ad9a9bc2d75784a52ed2d66")

    name = input_image_name({"_id": image_id, "mimeType": "image/jpeg"})

    assert name == f"IMG-{image_id.generation_time:%Y%m%d-%H%M%S}-52ed2d66.jpg"


def _storage() -> R2Storage:
    return R2Storage(
        Settings(
            mongodb_uri="mongodb://localhost:27017",
            jwt_secret_key="x" * 32,
            cloudflare_r2_endpoint_url="https://example.r2.cloudflarestorage.com",
            cloudflare_r2_access_key_id="key",
            cloudflare_r2_secret_access_key="secret",
            cloudflare_r2_persistent_bucket="persistent",
            cloudflare_r2_ephemeral_bucket="ephemeral",
        )
    )


def _signed_disposition(url: str) -> str:
    return parse_qs(urlparse(url).query)["response-content-disposition"][0]


def test_a_presigned_download_keeps_an_ascii_name_as_before():
    url = _storage().generate_download_url(
        key="exports/a.zip", persistent=True, download_name='Work "Lot" 1.zip'
    )

    assert _signed_disposition(url) == 'attachment; filename="Work Lot 1.zip"'


def test_a_presigned_download_of_a_unicode_name_is_header_safe():
    url = _storage().generate_download_url(
        key="exports/a.zip", persistent=True, download_name="Naira—ছবি.zip"
    )

    disposition = _signed_disposition(url)
    disposition.encode("latin-1")
    assert unquote(disposition.split("filename*=UTF-8''", 1)[1]) == "Naira—ছবি.zip"
