"""API routes bound to controller methods (Laravel: routes/api.php)."""
from __future__ import annotations

from fastapi import APIRouter

from app.Http.Controllers.evidence_controller import EvidenceController

router = APIRouter(prefix="/api/v1")
evidence = EvidenceController()


def health() -> dict:
    return {"status": "ok"}


router.add_api_route("/health", health, methods=["GET"])
router.add_api_route("/evidence/files", evidence.files, methods=["GET"], tags=["evidence"])
router.add_api_route("/evidence/parse", evidence.parse, methods=["POST"], tags=["evidence"])
router.add_api_route("/evidence/results/{case_id}", evidence.results, methods=["GET"], tags=["evidence"])
