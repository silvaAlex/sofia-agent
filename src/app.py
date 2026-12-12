from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints
from starlette.requests import Request

app = FastAPI(title="Sofia - Agente Financeiro", version="0.1.0")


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


def get_chat_runner() -> Callable[[str], dict[str, str]]:
    from src.agent.core import run_chat

    return run_chat


@app.get("/health")
def health() -> HealthResponse:
    return {"status": "ok"}


@app.post("/chat")
def chat(
    req: ChatRequest,
    run_chat: Callable[[str], dict[str, str]] = Depends(get_chat_runner),
) -> ChatResponse:
    # shortcut: session_id/profile accepted but not used; add session memory when persistence is defined.
    return run_chat(req.message)


@app.exception_handler(Exception)
async def handle_internal_error(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )
