"""Photo links shared by gym listings and reviews.

OpenGym stores no image files. A photo is a link to an image hosted elsewhere.
Only absolute https links to a named host are stored:

- never javascript:, data: or a path on this site;
- never http:, which the hosted (https) app would block or silently upgrade;
- never a link carrying a username or password, which every reader would see;
- never spaces or control characters, which urlsplit would quietly skip over
  (so the stored text could differ from what was checked) and which
  PostgreSQL text cannot hold in the case of NUL.

A blank link means no photo.
"""

from typing import Annotated
from urllib.parse import urlsplit

from pydantic import AfterValidator, StringConstraints

MAX_PHOTO_URL = 2048


def photo_url(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    value = value.strip()
    if any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F for ch in value):
        raise ValueError("Remove spaces and special characters from the photo link.")
    try:
        parts = urlsplit(value)
        hostname = parts.hostname
    except ValueError:
        raise ValueError("Use a full https:// image link.") from None
    if parts.scheme.lower() != "https" or not hostname:
        raise ValueError("Use a full https:// image link.")
    if parts.username is not None or parts.password is not None:
        raise ValueError("Remove the username or password from the photo link.")
    return value


PhotoUrl = Annotated[
    Annotated[str, StringConstraints(max_length=MAX_PHOTO_URL)] | None,
    AfterValidator(photo_url),
]
