from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import create_engine, delete, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from src.application.chat_service import ChatTurn
from src.infrastructure.models import ChatSession, Message, User, utc_now


class SessionOwnershipError(ValueError):
    pass


@dataclass(frozen=True)
class StoredMessage:
    id: int
    role: str
    content: str
    created_at: datetime


class SQLAlchemySessionStore:
    def __init__(
        self,
        database_url: str | None = None,
        *,
        engine: Engine | None = None,
        max_turns: int = 10,
    ):
        if max_turns < 1:
            raise ValueError("max_turns must be at least 1")
        if engine is None and database_url is None:
            raise ValueError("database_url or engine must be provided")
        self._engine = engine or create_engine(database_url, pool_pre_ping=True)
        self._session_factory = sessionmaker(
            bind=self._engine, expire_on_commit=False
        )
        self._max_turns = max_turns

    @staticmethod
    def _check_owner(chat_session: ChatSession, user_id: str | None) -> None:
        if chat_session.user_id != user_id:
            raise SessionOwnershipError("Session does not belong to this user")

    @staticmethod
    def _ensure_user(db: Session, user_id: str | None) -> None:
        if user_id is not None and db.get(User, user_id) is None:
            db.add(User(id=user_id))

    def get_history(
        self, session_id: str, user_id: str | None = None
    ) -> tuple[ChatTurn, ...]:
        with self._session_factory() as db:
            chat_session = db.get(ChatSession, session_id)
            if chat_session is None:
                return ()
            self._check_owner(chat_session, user_id)
            messages = db.scalars(
                select(Message)
                .where(Message.session_id == session_id)
                .order_by(Message.id.desc())
                .limit(self._max_turns * 2)
            ).all()

        messages.reverse()
        turns: list[ChatTurn] = []
        for index in range(0, len(messages) - 1, 2):
            user_message, assistant_message = messages[index : index + 2]
            if user_message.role == "user" and assistant_message.role == "assistant":
                turns.append(
                    ChatTurn(user=user_message.content, assistant=assistant_message.content)
                )
        return tuple(turns)

    def save_turn(
        self, session_id: str, turn: ChatTurn, user_id: str | None = None
    ) -> None:
        with self._session_factory.begin() as db:
            self._ensure_user(db, user_id)
            chat_session = db.get(ChatSession, session_id)
            if chat_session is None:
                chat_session = ChatSession(id=session_id, user_id=user_id)
                db.add(chat_session)
                db.flush()
            else:
                self._check_owner(chat_session, user_id)
                chat_session.updated_at = utc_now()
            db.add_all(
                (
                    Message(session_id=session_id, role="user", content=turn.user),
                    Message(
                        session_id=session_id,
                        role="assistant",
                        content=turn.assistant,
                    ),
                )
            )

    def get_message_page(
        self,
        session_id: str,
        *,
        before_id: int | None = None,
        limit: int = 50,
        user_id: str | None = None,
    ) -> tuple[StoredMessage, ...]:
        if limit < 1 or limit > 500:
            raise ValueError("limit must be between 1 and 500")
        with self._session_factory() as db:
            chat_session = db.get(ChatSession, session_id)
            if chat_session is None:
                return ()
            self._check_owner(chat_session, user_id)
            statement = select(Message).where(Message.session_id == session_id)
            if before_id is not None:
                statement = statement.where(Message.id < before_id)
            messages: Sequence[Message] = db.scalars(
                statement.order_by(Message.id.desc()).limit(limit)
            ).all()

        return tuple(
            StoredMessage(
                id=message.id,
                role=message.role,
                content=message.content,
                created_at=message.created_at,
            )
            for message in reversed(messages)
        )

    def delete_session(self, session_id: str, user_id: str | None = None) -> bool:
        with self._session_factory.begin() as db:
            chat_session = db.get(ChatSession, session_id)
            if chat_session is None:
                return False
            self._check_owner(chat_session, user_id)
            db.execute(delete(Message).where(Message.session_id == session_id))
            db.delete(chat_session)
            return True

    def delete_user(self, user_id: str) -> bool:
        with self._session_factory.begin() as db:
            if db.get(User, user_id) is None:
                return False
            session_ids = select(ChatSession.id).where(ChatSession.user_id == user_id)
            db.execute(delete(Message).where(Message.session_id.in_(session_ids)))
            db.execute(delete(ChatSession).where(ChatSession.user_id == user_id))
            db.execute(delete(User).where(User.id == user_id))
            return True
