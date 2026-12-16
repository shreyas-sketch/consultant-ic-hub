"""The Niche Expert (domain/event/expert.py): for an admin and the accounts an admin switches on. Everyone else gets 403."""
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from app.auth.sessions import current
from app.core.util import AppError
from app.domain.event import expert

router = APIRouter(prefix="/api/expert")


async def _user(request: Request, response: Response) -> dict:
    user, _ = await current(request, response)
    if not await expert.allowed(user):
        raise AppError("forbidden", "The Niche Expert isn't open for this account.", 403)
    return user


class AskIn(BaseModel):
    ws_id: str
    message: str


@router.get("/participants")
async def participants(request: Request, response: Response):
    await _user(request, response)
    return {"participants": await expert.participants()}


@router.get("/chat/{ws_id}")
async def chat(ws_id: str, request: Request, response: Response):
    user = await _user(request, response)
    kn = await expert.knowledge(ws_id)
    k = kn["k"]
    return {"messages": [{x: m.get(x) for x in ("role", "content", "sources", "at", "steps", "searches", "plan", "started", "took")} for m in await expert.history(user["_id"], ws_id)],
            "who": {"name": k.get("name") or "", "practice": k.get("practice") or "", "niche": k.get("niche") or k.get("ideal_client") or "",
                    "documents": len(kn["papers"]), "brain": bool(k.get("brain")),
                    "niche_doc": bool(k.get("niche_doc")), "cred_doc": bool(k.get("cred_doc"))}}


@router.post("/ask")
async def ask(body: AskIn, request: Request, response: Response):
    """Starts the task; the screen watches it at /run/{id}."""
    user = await _user(request, response)
    return await expert.start(user, body.ws_id, body.message)


@router.get("/run/{run_id}")
async def run(run_id: str, request: Request, response: Response):
    user = await _user(request, response)
    return await expert.run_state(user["_id"], run_id)


@router.post("/clear/{ws_id}")
async def clear(ws_id: str, request: Request, response: Response):
    user = await _user(request, response)
    await expert.clear(user["_id"], ws_id)
    return {"ok": True}
