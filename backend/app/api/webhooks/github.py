import json
from typing import Annotated

from fastapi import APIRouter, Header, Request, Response
from fastapi.responses import JSONResponse

from app.core.rate_limit import enforce_shared_rate_limit
from app.db.client import get_supabase_client
from app.db.github_repo import GitHubRepositoryStore
from app.db.scans_repo import ScansRepository
from app.db.webhook_events_repo import WebhookEventsRepository
from app.schemas.github import WebhookAck
from app.services.webhook_service import WebhookService

router = APIRouter(prefix="/webhook", tags=["webhooks"])


@router.post("/github", response_model=WebhookAck)
async def receive_github_webhook(
    request: Request,
    x_hub_signature_256: Annotated[str | None, Header()] = None,
    x_github_delivery: Annotated[str | None, Header()] = None,
    x_github_event: Annotated[str | None, Header()] = None,
) -> Response:
    client_ip = request.client.host if request.client else "unknown"
    await enforce_shared_rate_limit(
        bucket_key=f"github_webhook:{client_ip}",
        limit=120,
        window_seconds=60,
    )

    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8"))
        if not isinstance(payload, dict):
            payload = {}
    except Exception:
        payload = {}

    db = get_supabase_client()
    service = WebhookService(
        webhook_repo=WebhookEventsRepository(db),
        github_repo=GitHubRepositoryStore(db),
        scans_repo=ScansRepository(db),
    )
    status_code, ack = service.handle_github_webhook(
        raw_body=raw_body,
        signature_header=x_hub_signature_256,
        delivery_id=x_github_delivery,
        event_type=x_github_event,
        payload=payload,
    )

    if status_code == 202:
        worker = getattr(request.app.state, "scan_worker", None)
        if worker is not None:
            worker.notify()

    return JSONResponse(status_code=status_code, content=ack.model_dump())
