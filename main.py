"""uvicorn main:app --host 0.0.0.0 --port 8000 --reload"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from routes.api import router
from app.Domain.Ai.Exceptions import AiConfigurationError
from app.Domain.Storage.Exceptions import DatabaseConfigurationError, RecordNotFoundError
from app.Domain.Evidence.Exceptions import ConversionError, InvalidEvidenceError

log = logging.getLogger("kct")

app = FastAPI(title="KCT", version="0.2.0")
app.include_router(router)


# Exception to HTTP status mapping (Laravel: app/Exceptions/Handler.php)
def _error(status: int, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": str(exc)})


@app.exception_handler(RecordNotFoundError)
def record_not_found(_: Request, exc: RecordNotFoundError) -> JSONResponse:
    return _error(404, exc)


@app.exception_handler(DatabaseConfigurationError)
def database_misconfigured(_: Request, exc: DatabaseConfigurationError) -> JSONResponse:
    log.error("Database misconfigured: %s", exc)
    return _error(500, exc)


@app.exception_handler(AiConfigurationError)
def ai_misconfigured(_: Request, exc: AiConfigurationError) -> JSONResponse:
    log.error("AI misconfigured: %s", exc)
    return _error(500, exc)


@app.exception_handler(InvalidEvidenceError)
def invalid_evidence(_: Request, exc: InvalidEvidenceError) -> JSONResponse:
    return _error(400, exc)


@app.exception_handler(ConversionError)
def conversion_failed(_: Request, exc: ConversionError) -> JSONResponse:
    log.error("Evidence conversion failed: %s", exc)
    return _error(422, exc)


