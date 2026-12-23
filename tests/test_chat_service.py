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
        self.service.chat("Como funciona a taxa Selic?", session_id="sessao-a")
        self.service.chat("O que é CDI?", session_id="sessao-b")

        self.assertNotIn("Selic", self.agent_calls[1][2])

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
        service.chat("Como funciona a taxa Selic?", session_id="sessao")
        service.chat("O que é CDB?", session_id="sessao")
        service.chat("O que significa liquidez diária?", session_id="sessao")

        self.assertNotIn("Selic", calls[2][2])
        self.assertIn("Usuario: O que é CDB?\nSofia: O que é CDB?", calls[2][2])

    def test_ambiguous_multi_intent_message_returns_clarification_fallback(self):
        result = self.service.chat("Compare minha carteira e meus gastos")

        self.assertEqual(result["mode"], "esclarecimento")
        self.assertEqual(result["agent"], "roteador")
        self.assertEqual(set(result["clarification_options"]), {"gastos", "investimentos"})
        self.assertIn("esclarecer", result["reply"].lower())
        self.assertEqual(self.agent_calls, [])

    def test_low_confidence_message_returns_clarification_fallback(self):
        result = self.service.chat("Preciso de ajuda com dinheiro")

        self.assertEqual(result["mode"], "esclarecimento")
        self.assertEqual(result["agent"], "roteador")
        self.assertEqual(result["clarification_options"], ["educador", "investimentos", "gastos"])
        self.assertEqual(self.agent_calls, [])

    def test_user_can_clarify_intent_in_followup_turn(self):
        first = self.service.chat("Compare minha carteira e meus gastos", session_id="sessao-clarify")
        self.assertEqual(first["mode"], "esclarecimento")
        self.assertEqual(self.agent_calls, [])

        second = self.service.chat("investimentos", session_id="sessao-clarify")
        self.assertEqual(second["mode"], "investimentos")
        self.assertEqual(len(self.agent_calls), 1)
        self.assertEqual(self.agent_calls[0][1], "investimentos")
        self.assertIn("Compare minha carteira e meus gastos", self.agent_calls[0][2])

    def test_user_can_clarify_intent_by_option_number(self):
        first = self.service.chat("Compare minha carteira e meus gastos", session_id="sessao-num")
        options = first["clarification_options"]
        expected_mode = options[0]

        second = self.service.chat("1", session_id="sessao-num")
        self.assertEqual(second["mode"], expected_mode)
        self.assertEqual(self.agent_calls[0][1], expected_mode)

    def test_user_can_correct_intent_using_negation(self):
        result = self.service.chat("Não quero falar de gastos, quero investir em CDB")

        self.assertEqual(result["mode"], "investimentos")
        self.assertEqual(self.agent_calls[0][1], "investimentos")


if __name__ == "__main__":
    unittest.main()
