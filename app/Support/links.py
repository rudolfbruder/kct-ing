"""Browser links to files in a Google Cloud Storage bucket.

    browser_link("gs://kct-evidence/KC-0472/EV-07.pdf")
    # https://storage.cloud.google.com/kct-evidence/KC-0472/EV-07.pdf
    folder_link("gs://kct-evidence/KC-0472/EV-07.structure/")
    # https://console.cloud.google.com/storage/browser/kct-evidence/KC-0472/EV-07.structure/

These links do not give access by themselves: Google asks for a login and checks that the account
may read the bucket, on every click. No signed (public) links are made.
For anything that is not in a bucket (a local folder) they return "".
"""
from __future__ import annotations

from urllib.parse import quote

FILE_URL = "https://storage.cloud.google.com/"
FOLDER_URL = "https://console.cloud.google.com/storage/browser/"


def browser_link(uri: str) -> str:
    if not uri.startswith("gs://"):
        return ""
    return FILE_URL + quote(uri.removeprefix("gs://"), safe="/")


def folder_link(uri: str) -> str:
    if not uri.startswith("gs://"):
        return ""
    return FOLDER_URL + quote(uri.removeprefix("gs://"), safe="/")
