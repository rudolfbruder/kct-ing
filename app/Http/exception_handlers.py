"""Exceptions to HTTP status codes (Laravel: app/Exceptions/Handler.php). main.py calls register()."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.Domain.Ai.Exceptions import AiConfigurationError
from app.Domain.Bench.Exceptions import CaseExistsError
from app.Domain.Evidence.Exceptions import ConversionError, InvalidEvidenceError, UnsupportedEvidence
from app.Domain.Storage.Exceptions import DatabaseConfigurationError, RecordNotFoundError

log = logging.getLogger("kct")

# exception class, HTTP status, logged as an error (a problem on our side)
STATUSES = [
    (RecordNotFoundError, 404, False),
    (CaseExistsError, 409, False),
    (InvalidEvidenceError, 400, False),
    (UnsupportedEvidence, 415, False),
    (ConversionError, 422, True),
    (DatabaseConfigurationError, 500, True),
    (AiConfigurationError, 500, True),
]


def register(app: FastAPI) -> None:
    for exception, status, logged in STATUSES:
        app.add_exception_handler(exception, _handler(status, logged))


def _handler(status: int, logged: bool):
    def handle(_: Request, exc: Exception) -> JSONResponse:
        if logged:
            log.error("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=status, content={"detail": str(exc)})
    return handle
