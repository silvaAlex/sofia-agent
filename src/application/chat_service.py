import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from src.agent.guardrails import Guardrails, REFUSAL_MESSAGES
from src.agent.intent import INTENT_ORDER, IntentName
from src.agent.mode import build_clarification_reply, classify_intent
from src.agent.schema import AgentReply
from src.tools.history_store import write_analysis


@dataclass(frozen=True)
class ChatTurn:
    user: str
    assistant: str


class SessionStore(Protocol):
    def get_history(
        self, session_id: str, user_id: str | None = None
    ) -> tuple[ChatTurn, ...]: ...

    def save_turn(
        self, session_id: str, turn: ChatTurn, user_id: str | None = None
    ) -> None: ...


class InMemorySessionStore:
    def __init__(self, max_turns: int = 10):
        if max_turns < 1:
            raise ValueError("max_turns must be at least 1")
        self._max_turns = max_turns
        self._sessions: dict[tuple[str | None, str], list[ChatTurn]] = {}

    def get_history(
        self, session_id: str, user_id: str | None = None
    ) -> tuple[ChatTurn, ...]:
        return tuple(self._sessions.get((user_id, session_id), ()))

    def save_turn(
        self, session_id: str, turn: ChatTurn, user_id: str | None = None
    ) -> None:
        history = self._sessions.setdefault((user_id, session_id), [])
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
        self._pending_clarifications: dict[str, tuple[IntentName, ...]] = {}

    def chat(
        self, message, session_id=None, profile=None, user_id=None
    ) -> dict[str, Any]:
        input_check = Guardrails.check_input(message)
        if not input_check.allowed:
            return {"reply": REFUSAL_MESSAGES[input_check.reason], "mode": "bloqueado", "agent": "guardrail"}

        pending_options = (
            self._pending_clarifications.get(session_id) if session_id else None
        )
        classification = classify_intent(
            message,
            pending_clarification=pending_options is not None,
            candidate_options=pending_options,
        )

        if classification.mode == "esclarecimento":
            options = classification.candidate_intents or INTENT_ORDER
            if session_id:
                self._pending_clarifications[session_id] = options
            reply_text = build_clarification_reply(classification)
            if session_id:
                self._session_store.save_turn(
                    session_id,
                    ChatTurn(user=message, assistant=reply_text),
                    user_id=user_id,
                )
            return {
                "reply": reply_text,
                "mode": "esclarecimento",
                "agent": "roteador",
                "clarification_options": list(options),
                "intent_confidence": round(classification.confidence, 4),
            }

        if session_id:
            self._pending_clarifications.pop(session_id, None)

        mode = classification.mode
        context = self._context_provider()
        if profile:
            context += "\n\nPerfil informado pelo usuario:\n" + json.dumps(profile, ensure_ascii=False, sort_keys=True)
        if session_id:
            history = self._session_store.get_history(session_id, user_id=user_id)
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

        response: dict[str, Any] = {
            "reply": reply_text,
            "mode": mode,
            "agent": agent_name,
            **({"markdown_path": markdown_path} if markdown_path else {}),
        }
        if session_id:
            self._session_store.save_turn(
                session_id,
                ChatTurn(user=message, assistant=reply_text),
                user_id=user_id,
            )
        return response