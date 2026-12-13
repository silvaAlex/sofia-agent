from functools import lru_cache
from typing import Annotated, Literal

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints
from starlette.requests import Request

from src.application.chat_service import ChatService, InMemorySessionStore

app = FastAPI(title="Sofia - Agente Financeiro", version="0.1.0")
_session_store = InMemorySessionStore()


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    session_id: str | None = None
    profile: dict | None = None


class HealthResponse(BaseModel):
    status: Literal["ok"]


class ChatResponse(BaseModel):
    reply: str
    mode: str
    agent: str


@lru_cache
def get_chat_service() -> ChatService:
    from src.agent.core import run_agent
    from src.tools.knowledge_loader import load_core

    return ChatService(
        agent_runner=run_agent,
        context_provider=load_core,
        session_store=_session_store,
    )


@app.get("/health")
def health() -> HealthResponse:
    return {"status": "ok"}


@app.post("/chat")
def chat(
    req: ChatRequest,
    service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    return service.chat(req.message, session_id=req.session_id, profile=req.profile)


@app.exception_handler(Exception)
async def handle_internal_error(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )
