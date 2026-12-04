"""API routes bound to controller methods (Laravel: routes/api.php).

Controllers are in app/Http/Controllers/ and only call actions and queries of boot().
"""
from __future__ import annotations

from fastapi import APIRouter

from app.Http.Controllers.ai_controller import AiController
from app.Http.Controllers.case_controller import CaseController
from app.Http.Controllers.evidence_controller import EvidenceController
from app.Http.Controllers.run_controller import RunController

router = APIRouter(prefix="/api/v1")

ai, cases, runs, evidence = AiController(), CaseController(), RunController(), EvidenceController()


def health() -> dict:
    return {"status": "ok"}


router.add_api_route("/health", health, methods=["GET"])
router.add_api_route("/ask", ai.ask, methods=["POST"], tags=["ai"])

router.add_api_route("/cases", cases.index, methods=["GET"], tags=["bench"])
router.add_api_route("/cases", cases.store, methods=["POST"], status_code=201, tags=["bench"])
router.add_api_route("/cases/import", cases.import_cases, methods=["POST"], tags=["bench"])
router.add_api_route("/cases/export", cases.export_cases, methods=["GET"], tags=["bench"])
router.add_api_route("/cases/{reference}", cases.show, methods=["GET"], tags=["bench"])
router.add_api_route("/cases/{reference}", cases.update, methods=["PUT"], tags=["bench"])
router.add_api_route("/cases/{reference}/evidence", cases.evidence, methods=["GET"], tags=["bench"])
router.add_api_route("/cases/{reference}/evidence", cases.upload_evidence, methods=["POST"], tags=["bench"])
router.add_api_route("/cases/{reference}/runs", runs.store, methods=["POST"], status_code=201, tags=["bench"])
router.add_api_route("/runs", runs.index, methods=["GET"], tags=["bench"])
router.add_api_route("/runs/{run_id}", runs.show, methods=["GET"], tags=["bench"])

router.add_api_route("/evidence/parse", evidence.parse, methods=["POST"], tags=["evidence"])
