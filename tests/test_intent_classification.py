import json
import unittest

from src.agent.intent import (
    DEFAULT_DATASET_PATH,
    INTENT_CATALOG,
    INTENT_ORDER,
    IntentClassifier,
    build_clarification_reply,
    evaluate_dataset,
)


class IntentClassificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.classifier = IntentClassifier()
        cls.dataset = json.loads(DEFAULT_DATASET_PATH.read_text(encoding="utf-8"))

    def test_versioned_dataset_has_all_catalog_intents_and_edge_cases(self):
        self.assertEqual(self.dataset["version"], "1.0.0")
        for intent in INTENT_ORDER:
            self.assertIn(intent, INTENT_CATALOG)
            examples = self.dataset["intents"][intent]
            self.assertGreaterEqual(len(examples), 15)

        edge_cases = self.dataset["edge_cases"]
        self.assertGreaterEqual(len(edge_cases["negation"]), 6)
        self.assertGreaterEqual(len(edge_cases["ambiguity"]), 6)
        self.assertGreaterEqual(len(edge_cases["multi_intent"]), 5)

    def test_dataset_leave_one_out_metrics_meet_quality_thresholds(self):
        report = evaluate_dataset()

        self.assertEqual(report.dataset_version, "1.0.0")
        self.assertGreaterEqual(report.accuracy, 0.90)
        self.assertGreaterEqual(report.macro_f1, 0.90)
        for intent in INTENT_ORDER:
            metrics = report.per_intent[intent]
            with self.subTest(intent=intent):
                self.assertGreaterEqual(metrics.precision, 0.85)
                self.assertGreaterEqual(metrics.recall, 0.85)
                self.assertGreaterEqual(metrics.f1, 0.85)

        self.assertEqual(report.negation_passed, report.negation_total)
        self.assertEqual(report.ambiguity_passed, report.ambiguity_total)
        self.assertEqual(report.multi_intent_passed, report.multi_intent_total)

    def test_classifies_paraphrases_without_exact_keyword_match(self):
        cases = (
            ("Qual a diferença entre títulos prefixados e pós-fixados?", "educador"),
            ("Estou gastando acima do meu salário e preciso equilibrar as contas", "gastos"),
            ("Tenho perfil moderado e quero rebalancear minha alocação", "investimentos"),
        )
        for text, expected in cases:
            with self.subTest(text=text):
                result = self.classifier.classify(text)
                self.assertEqual(result.mode, expected)
                self.assertEqual(result.status, "confident")

    def test_handles_negation_and_contrastive_correction(self):
        cases = (
            ("Não quero investir agora, só quero organizar meus gastos", "gastos", "investimentos"),
            ("Na verdade, quis dizer meus gastos do cartão", "gastos", None),
            ("Corrigindo: prefiro falar sobre minha carteira de investimentos", "investimentos", None),
            ("Sem falar de despesas, me explique o que significa liquidez", "educador", "gastos"),
        )
        for text, expected, excluded in cases:
            with self.subTest(text=text):
                result = self.classifier.classify(text)
                self.assertEqual(result.mode, expected)
                self.assertEqual(result.status, "confident")
                if excluded is not None:
                    self.assertIn(excluded, result.negated_intents)

    def test_handles_ambiguous_and_multi_intent_messages_explicitly(self):
        for text in ("Oi", "Me ajuda", "Preciso de ajuda com dinheiro", ""):
            with self.subTest(text=text):
                result = self.classifier.classify(text)
                self.assertEqual(result.mode, "esclarecimento")
                self.assertEqual(result.status, "low_confidence")
                self.assertIsNone(result.intent)

        multi = self.classifier.classify("Compare minha carteira e meus gastos")
        self.assertEqual(multi.mode, "esclarecimento")
        self.assertEqual(multi.status, "ambiguous")
        self.assertEqual(set(multi.candidate_intents), {"gastos", "investimentos"})

    def test_clarification_selection_and_reply_builder(self):
        ambiguous = self.classifier.classify("Compare minha carteira e meus gastos")
        reply = build_clarification_reply(ambiguous)

        self.assertIn("gastos", reply)
        self.assertIn("investimentos", reply)
        self.assertIn("1.", reply)
        self.assertIn("2.", reply)

        resolved_by_name = self.classifier.classify("gastos", pending_clarification=True)
        self.assertEqual(resolved_by_name.mode, "gastos")
        self.assertEqual(resolved_by_name.status, "confident")

        resolved_by_number = self.classifier.classify(
            "2",
            pending_clarification=True,
            candidate_options=("gastos", "investimentos"),
        )
        self.assertEqual(resolved_by_number.mode, "investimentos")
        self.assertEqual(resolved_by_number.status, "confident")


if __name__ == "__main__":
    unittest.main()
