import unittest

from src.agent.schema import AgentReply, InvestimentoPayload
from src.application.chat_service import ChatService, InMemorySessionStore


class ChatServiceTests(unittest.TestCase):
    def setUp(self):
        self.agent_calls = []

        def run_agent(message, mode, context):
            self.agent_calls.append((message, mode, context))
            return {"reply": "Resposta", "agent": "Agente de teste"}

        self.service = ChatService(
            agent_runner=run_agent,
            context_provider=lambda: "Contexto base",
            session_store=InMemorySessionStore(),
        )

    def test_routes_mode_and_returns_agent_result(self):
        result = self.service.chat("Quero investir em CDB")

        self.assertEqual(
            result,
            {
                "reply": "Resposta",
                "mode": "investimentos",
                "agent": "Agente de teste",
            },
        )
        self.assertEqual(self.agent_calls[0][1:], ("investimentos", "Contexto base"))

    def test_validates_typed_agent_reply_and_adds_investment_disclaimer(self):
        service = ChatService(
            agent_runner=lambda message, mode, context: AgentReply(
                reply="Analise",
                payload=InvestimentoPayload(),
                confidence="alta",
            ),
            context_provider=lambda: "",
            session_store=InMemorySessionStore(),
        )

        result = service.chat("Quero investir em CDB")

        self.assertIn("Isso não é uma recomendação de investimento", result["reply"])

    def test_passes_profile_and_recent_session_history_to_agent(self):
        self.service.chat("Quero investir", session_id="sessao", profile={"objetivo": "casa"})
        self.service.chat("E os riscos?", session_id="sessao")

        message, mode, context = self.agent_calls[1]
        self.assertEqual((message, mode), ("E os riscos?", "educador"))
        self.assertIn('"objetivo": "casa"', self.agent_calls[0][2])
        self.assertIn("Usuario: Quero investir\nSofia: Resposta", context)

    def test_does_not_share_history_between_sessions(self):
        self.service.chat("Primeira", session_id="sessao-a")
        self.service.chat("Outra", session_id="sessao-b")

        self.assertNotIn("Primeira", self.agent_calls[1][2])

    def test_session_store_keeps_only_configured_recent_turns(self):
        calls = []

        def run_agent(message, mode, context):
            calls.append((message, mode, context))
            return {"reply": message, "agent": "Agente"}

        service = ChatService(
            agent_runner=run_agent,
            context_provider=lambda: "",
            session_store=InMemorySessionStore(max_turns=1),
        )
        service.chat("Primeira", session_id="sessao")
        service.chat("Segunda", session_id="sessao")
        service.chat("Terceira", session_id="sessao")

        self.assertNotIn("Primeira", calls[2][2])
        self.assertIn("Usuario: Segunda\nSofia: Segunda", calls[2][2])


if __name__ == "__main__":
    unittest.main()
