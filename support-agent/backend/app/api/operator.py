"""Public operator status (u5, BR4.1): is operator mode on, and is the sent token valid?

Always HTTP 200, never 401, never a reason and never the token. A false `authorized`
answer is logged so probing leaves a trace (NFR9.14).
"""

import logging

from fastapi import APIRouter, Request

from app.operator_auth import active_settings, check_credential
from app.schemas import OperatorStatus

router = APIRouter(prefix="/api/operator", tags=["operator"])
log = logging.getLogger(__name__)


@router.get("/status", response_model=OperatorStatus, response_model_exclude_none=True)
async def operator_status(request: Request) -> OperatorStatus:
    settings = active_settings()
    header = request.headers.get("authorization")
    if header is None:
        return OperatorStatus(enabled=settings.enabled)
    authorized = check_credential(header, settings) == "valid"
    if not authorized:
        log.warning("component=operator event=status_check_failed")
    return OperatorStatus(enabled=settings.enabled, authorized=authorized)
