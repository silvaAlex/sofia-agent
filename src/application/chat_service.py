import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol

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
        agent_runner: Callable[[str, str, str], Mapping[str, str]],
        context_provider: Callable[[], str],
        session_store: SessionStore,
    ):
        self._agent_runner = agent_runner
        self._context_provider = context_provider
        self._session_store = session_store

    def chat(
        self,
        message: str,
        session_id: str | None = None,
        profile: Mapping[str, object] | None = None,
    ) -> dict[str, str]:
        mode = detect_mode(message)
        context = self._context_provider()
        if profile:
            context += "\n\nPerfil informado pelo usuario:\n" + json.dumps(
                profile, ensure_ascii=False, sort_keys=True
            )

        if session_id:
            history = self._session_store.get_history(session_id)
            if history:
                context += "\n\nHistorico recente da sessao:\n" + "\n".join(
                    f"Usuario: {turn.user}\nSofia: {turn.assistant}" for turn in history
                )

        result = self._agent_runner(message, mode, context)
        response = {
            "reply": result["reply"],
            "mode": mode,
            "agent": result["agent"],
        }
        if session_id:
            self._session_store.save_turn(
                session_id,
                ChatTurn(user=message, assistant=response["reply"]),
            )
        return response
