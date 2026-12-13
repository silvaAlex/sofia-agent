import unittest
from unittest.mock import Mock

from fastapi.testclient import TestClient

from src.app import app, get_chat_service


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.chat_service = Mock()
        self.chat_service.chat.return_value = {
            "reply": "Resposta de teste",
            "mode": "educador",
            "agent": "Consultor Financeiro Educador",
        }
        app.dependency_overrides[get_chat_service] = lambda: self.chat_service
        self.client = TestClient(app, raise_server_exceptions=False)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_health_returns_expected_status_schema(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_chat_accepts_valid_request_and_returns_expected_schema(self):
        response = self.client.post(
            "/chat",
            json={
                "message": "Como funciona a Selic?",
                "session_id": "test-session",
                "profile": {"goal": "learn"},
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "reply": "Resposta de teste",
                "mode": "educador",
                "agent": "Consultor Financeiro Educador",
            },
        )
        self.chat_service.chat.assert_called_once_with(
            "Como funciona a Selic?",
            session_id="test-session",
            profile={"goal": "learn"},
        )

    def test_chat_rejects_missing_empty_and_whitespace_only_messages(self):
        for payload in ({}, {"message": ""}, {"message": "   "}):
            with self.subTest(payload=payload):
                response = self.client.post("/chat", json=payload)

                self.assertEqual(response.status_code, 422)

        self.chat_service.chat.assert_not_called()

    def test_chat_does_not_expose_internal_error_details(self):
        self.chat_service.chat.side_effect = RuntimeError("secret-token stack trace")

        response = self.client.post("/chat", json={"message": "Oi"})

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"detail": "Internal server error"})
        self.assertNotIn("secret-token", response.text)
        self.assertNotIn("Traceback", response.text)


if __name__ == "__main__":
    unittest.main()
