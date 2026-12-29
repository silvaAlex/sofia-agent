import unittest
import tempfile
from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.pool import StaticPool

from src.application.chat_service import ChatTurn
from src.infrastructure.models import Base, ChatSession, Message, User
from src.infrastructure.session_store import (
    SQLAlchemySessionStore,
    SessionOwnershipError,
)


class SQLAlchemySessionStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "sofia.db"
        self.engine = create_engine(
            f"sqlite:///{self.database_path}",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.store = SQLAlchemySessionStore(engine=self.engine, max_turns=1)

    def tearDown(self):
        self.engine.dispose()
        self.temporary_directory.cleanup()

    def test_persists_turns_and_returns_stable_paginated_messages(self):
        self.store.save_turn(
            "session-a",
            ChatTurn(user="Pergunta 1", assistant="Resposta 1"),
            user_id="user-a",
        )
        self.store.save_turn(
            "session-a",
            ChatTurn(user="Pergunta 2", assistant="Resposta 2"),
            user_id="user-a",
        )

        self.engine.dispose()
        self.engine = create_engine(f"sqlite:///{self.database_path}")
        restarted_store = SQLAlchemySessionStore(engine=self.engine, max_turns=1)
        history = restarted_store.get_history("session-a", user_id="user-a")
        self.assertEqual(
            history,
            (ChatTurn(user="Pergunta 2", assistant="Resposta 2"),),
        )

        latest = restarted_store.get_message_page(
            "session-a", limit=2, user_id="user-a"
        )
        previous = restarted_store.get_message_page(
            "session-a",
            before_id=latest[0].id,
            limit=2,
            user_id="user-a",
        )
        self.assertEqual([item.content for item in latest], ["Pergunta 2", "Resposta 2"])
        self.assertEqual([item.content for item in previous], ["Pergunta 1", "Resposta 1"])
        self.assertEqual(latest[0].role, "user")
        self.assertIsNotNone(latest[0].created_at)
        self.assertLess(previous[-1].id, latest[0].id)

    def test_session_is_scoped_to_its_user(self):
        self.store.save_turn(
            "session-a",
            ChatTurn(user="Privado", assistant="Resposta"),
            user_id="user-a",
        )

        with self.assertRaises(SessionOwnershipError):
            self.store.get_history("session-a", user_id="user-b")
        with self.assertRaises(SessionOwnershipError):
            self.store.get_history("session-a")
        with self.assertRaises(SessionOwnershipError):
            self.store.save_turn(
                "session-a",
                ChatTurn(user="Intrusão", assistant="Resposta"),
                user_id="user-b",
            )

    def test_deleting_user_removes_sessions_and_messages(self):
        self.store.save_turn(
            "session-a",
            ChatTurn(user="Pergunta", assistant="Resposta"),
            user_id="user-a",
        )
        self.store.save_turn(
            "session-b",
            ChatTurn(user="Outra", assistant="Resposta"),
            user_id="user-a",
        )
        self.store.save_turn(
            "session-c",
            ChatTurn(user="De outro", assistant="Resposta"),
            user_id="user-b",
        )

        self.assertTrue(self.store.delete_user("user-a"))
        with self.engine.connect() as connection:
            self.assertEqual(
                connection.scalar(select(func.count()).select_from(User)), 1
            )
            self.assertEqual(
                connection.scalar(select(func.count()).select_from(ChatSession)), 1
            )
            self.assertEqual(
                connection.scalar(select(func.count()).select_from(Message)), 2
            )
        self.assertFalse(self.store.delete_user("user-a"))

    def test_rejects_invalid_page_size(self):
        for limit in (0, 501):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                self.store.get_message_page("session-a", limit=limit)


if __name__ == "__main__":
    unittest.main()
