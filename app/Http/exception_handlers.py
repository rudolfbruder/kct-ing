"""Turns our exceptions into HTTP answers (Laravel: app/Exceptions/Handler.php). main.py calls register()."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.Domain.Evidence.Exceptions import (EvidenceNotFound, InvalidEvidenceError, StorageConfigurationError,
                                            UnsupportedEvidence)

log = logging.getLogger("kct")

STATUS_CODES = {
    EvidenceNotFound: 404,
    UnsupportedEvidence: 415,
    InvalidEvidenceError: 422,
    StorageConfigurationError: 500,
}


def register(app: FastAPI) -> None:
    for exception in STATUS_CODES:
        app.add_exception_handler(exception, handle)


def handle(_: Request, exc: Exception) -> JSONResponse:
    # A 500 is a problem on our side (wrong settings), so it is also written to the log.
    status = STATUS_CODES[type(exc)]
    if status >= 500:
        log.error("%s: %s", type(exc).__name__, exc)
    return JSONResponse(status_code=status, content={"detail": str(exc)})
