import unittest
from unittest.mock import Mock

from fastapi.testclient import TestClient

from src.api.v1.schemas import (
    API_VERSION,
    MAX_MESSAGE_LENGTH,
    MAX_PROFILE_BYTES,
    MAX_PROFILE_KEYS,
    MAX_SESSION_ID_LENGTH,
)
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
        for path in ("/health", "/v1/health"):
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers.get("X-API-Version"), API_VERSION)
                self.assertEqual(response.json(), {"status": "ok"})

    def test_chat_accepts_valid_request_and_returns_expected_schema(self):
        for path in ("/chat", "/v1/chat"):
            with self.subTest(path=path):
                self.chat_service.chat.reset_mock()
                response = self.client.post(
                    path,
                    json={
                        "message": "  Como funciona a Selic?  ",
                        "session_id": "test-session",
                        "user_id": "test-user",
                        "profile": {"goal": "learn"},
                    },
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers.get("X-API-Version"), API_VERSION)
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
                    user_id="test-user",
                )

    def test_chat_accepts_clarification_fallback_response(self):
        self.chat_service.chat.return_value = {
            "reply": "Você pode esclarecer a intenção?",
            "mode": "esclarecimento",
            "agent": "roteador",
            "clarification_options": ["gastos", "investimentos"],
            "intent_confidence": 0.42,
        }

        response = self.client.post(
            "/v1/chat",
            json={"message": "Compare minha carteira e meus gastos"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "reply": "Você pode esclarecer a intenção?",
                "mode": "esclarecimento",
                "agent": "roteador",
                "clarification_options": ["gastos", "investimentos"],
                "intent_confidence": 0.42,
            },
        )

    def test_chat_rejects_missing_empty_and_whitespace_only_messages(self):
        for payload in ({}, {"message": ""}, {"message": "   "}):
            with self.subTest(payload=payload):
                response = self.client.post("/chat", json=payload)

                self.assertEqual(response.status_code, 422)
                body = response.json()
                self.assertEqual(body["detail"], "Validation error")
                self.assertEqual(body["error"]["code"], "validation_error")
                self.assertTrue(body["error"]["details"])

        self.chat_service.chat.assert_not_called()

    def test_chat_rejects_message_exceeding_max_length(self):
        oversized_message = "a" * (MAX_MESSAGE_LENGTH + 1)

        response = self.client.post("/v1/chat", json={"message": oversized_message})

        self.assertEqual(response.status_code, 422)
        body = response.json()
        self.assertEqual(body["error"]["code"], "validation_error")
        self.assertEqual(body["error"]["details"][0]["field"], "message")
        self.chat_service.chat.assert_not_called()

    def test_chat_rejects_invalid_session_id(self):
        invalid_ids = [
            "",
            "   ",
            "../etc/passwd",
            "sessao com espaco",
            "a" * (MAX_SESSION_ID_LENGTH + 1),
        ]
        for session_id in invalid_ids:
            with self.subTest(session_id=session_id):
                response = self.client.post(
                    "/v1/chat",
                    json={"message": "Oi", "session_id": session_id},
                )

                self.assertEqual(response.status_code, 422)
                body = response.json()
                self.assertEqual(body["error"]["code"], "validation_error")
                self.assertEqual(body["error"]["details"][0]["field"], "session_id")

        self.chat_service.chat.assert_not_called()

    def test_chat_rejects_user_id_without_session_id(self):
        response = self.client.post(
            "/v1/chat",
            json={"message": "Oi", "user_id": "test-user"},
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "validation_error")
        self.chat_service.chat.assert_not_called()

    def test_chat_rejects_extra_fields_and_oversized_profile(self):
        extra_response = self.client.post(
            "/v1/chat",
            json={"message": "Oi", "unexpected": "value"},
        )
        self.assertEqual(extra_response.status_code, 422)
        self.assertEqual(extra_response.json()["error"]["code"], "validation_error")

        too_many_keys = {f"k{i}": i for i in range(MAX_PROFILE_KEYS + 1)}
        keys_response = self.client.post(
            "/v1/chat",
            json={"message": "Oi", "profile": too_many_keys},
        )
        self.assertEqual(keys_response.status_code, 422)

        too_large_profile = {"bio": "x" * MAX_PROFILE_BYTES}
        bytes_response = self.client.post(
            "/v1/chat",
            json={"message": "Oi", "profile": too_large_profile},
        )
        self.assertEqual(bytes_response.status_code, 422)
        self.chat_service.chat.assert_not_called()

    def test_chat_does_not_expose_internal_error_details(self):
        self.chat_service.chat.side_effect = RuntimeError("secret-token stack trace")

        response = self.client.post("/v1/chat", json={"message": "Oi"})

        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.json(),
            {
                "detail": "Internal server error",
                "error": {
                    "code": "internal_error",
                    "message": "Internal server error",
                },
            },
        )
        self.assertNotIn("secret-token", response.text)
        self.assertNotIn("Traceback", response.text)

    def test_unknown_route_returns_stable_error_envelope(self):
        response = self.client.get("/v1/non-existent")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.json(),
            {
                "detail": "Not Found",
                "error": {
                    "code": "http_404",
                    "message": "Not Found",
                },
            },
        )

    def test_openapi_reflects_versioned_contracts_and_limits(self):
        response = self.client.get("/openapi.json")
        self.assertEqual(response.status_code, 200)
        spec = response.json()

        self.assertIn("/v1/chat", spec["paths"])
        self.assertIn("/v1/health", spec["paths"])
        self.assertIn("/chat", spec["paths"])
        self.assertIn("/health", spec["paths"])

        chat_op = spec["paths"]["/v1/chat"]["post"]
        self.assertIn("422", chat_op["responses"])
        self.assertIn("500", chat_op["responses"])

        schemas = spec["components"]["schemas"]
        self.assertIn("ChatRequest", schemas)
        self.assertIn("ChatResponse", schemas)
        self.assertIn("HealthResponse", schemas)
        self.assertIn("ErrorResponse", schemas)

        msg_schema = schemas["ChatRequest"]["properties"]["message"]
        self.assertEqual(msg_schema["maxLength"], MAX_MESSAGE_LENGTH)
        self.assertEqual(msg_schema["minLength"], 1)


if __name__ == "__main__":
    unittest.main()
