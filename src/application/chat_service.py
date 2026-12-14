from src.agent.guardrails import Guardrails, REFUSAL_MESSAGES
from src.tools.history_store import write_analysis

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol

from src.agent.schema import AgentReply
from src.agent.mode import detect_mode


@dataclass(frozen=True)
class ChatTurn:
    user: str
    assistant: str

class SessionStore(Protocol):
    def get_history(self, session_id: str) -> tuple[ChatTurn, ...]: ...

    def save_turn(self, session_id: str, turn: ChatTurn) -> None: ...


class InMemorySessionStore:
    def __init__(self, max_turns: int = 10):
        if max_turns < 1:
            raise ValueError("max_turns must be at least 1")
        self._max_turns = max_turns
        self._sessions: dict[str, list[ChatTurn]] = {}

    def get_history(self, session_id: str) -> tuple[ChatTurn, ...]:
        return tuple(self._sessions.get(session_id, ()))

    def save_turn(self, session_id: str, turn: ChatTurn) -> None:
        history = self._sessions.setdefault(session_id, [])
        history.append(turn)
        del history[:-self._max_turns]

class ChatService:
    def __init__(
        self,
        agent_runner: Callable[[str, str, str], Mapping[str, str] | AgentReply],
        context_provider: Callable[[], str],
        session_store: SessionStore,
    ):
        self._agent_runner = agent_runner
        self._context_provider = context_provider
        self._session_store = session_store

    def chat(self, message, session_id=None, profile=None) -> dict[str, str]:
        input_check = Guardrails.check_input(message)
        if not input_check.allowed:
            return {"reply": REFUSAL_MESSAGES[input_check.reason], "mode": "bloqueado", "agent": "guardrail"}

        mode = detect_mode(message)
        context = self._context_provider()
        if profile:
            context += "\n\nPerfil informado pelo usuario:\n" + json.dumps(profile, ensure_ascii=False, sort_keys=True)
        if session_id:
            history = self._session_store.get_history(session_id)
            if history:
                context += "\n\nHistorico recente da sessao:\n" + "\n".join(
                    f"Usuario: {turn.user}\nSofia: {turn.assistant}" for turn in history
                )

        agent_reply = self._agent_runner(message, mode, context)
        if isinstance(agent_reply, AgentReply):
            agent_reply = Guardrails.check_output(agent_reply)
            reply_text = agent_reply.reply
            agent_name = mode
        else:
            reply_text = agent_reply["reply"]
            agent_name = agent_reply.get("agent", mode)

        markdown_path = None
        if isinstance(agent_reply, AgentReply) and (
            agent_reply.payload.mode == "investimentos"
            and agent_reply.payload.ticker
            and agent_reply.payload.markdown_content
        ):
            result = write_analysis(
                ticker=agent_reply.payload.ticker,
                asset_type=agent_reply.payload.asset_type or "outro",
                content=agent_reply.payload.markdown_content,
                thesis_summary=agent_reply.payload.thesis_summary,
                confidence=agent_reply.confidence,
            )
            markdown_path = result["markdown_path"]

        response = {
            "reply": reply_text,
            "mode": mode,
            "agent": agent_name,
            **({"markdown_path": markdown_path} if markdown_path else {}),
        }
        if session_id:
            self._session_store.save_turn(session_id, ChatTurn(user=message, assistant=reply_text))
        return response