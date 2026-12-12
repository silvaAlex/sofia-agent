from fastapi import FastAPI
from pydantic import BaseModel

from src.agent.core import run_chat

app = FastAPI(title="Sofia - Agente Financeiro", version="0.1.0")


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    profile: dict | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat")
def chat(req: ChatRequest):
    # shortcut: session_id/profile accepted but not used; add session memory when persistence is defined.
    return run_chat(req.message)
