"""API routes bound to controller methods (Laravel: routes/api.php)."""
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/api/v1")


def health() -> dict:
    return {"status": "ok"}


router.add_api_route("/health", health, methods=["GET"])
