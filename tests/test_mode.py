import unittest

from src.agent.mode import detect_mode


class DetectModeTests(unittest.TestCase):
    def test_selects_mode_from_keywords(self):
        cases = (
            ("Quero investir em CDB", "investimentos"),
            ("Analise meus gastos", "gastos"),
            ("Como funciona a taxa Selic?", "educador"),
        )
        for message, expected in cases:
            with self.subTest(message=message):
                self.assertEqual(detect_mode(message), expected)

    def test_ambiguous_multi_intent_returns_clarification_mode(self):
        self.assertEqual(
            detect_mode("Compare minha carteira e meus gastos"),
            "esclarecimento",
        )

    def test_keyword_inside_another_word_does_not_match(self):
        self.assertEqual(detect_mode("Quero entender o reinvestimento"), "educador")

    def test_empty_message_defaults_to_education_mode(self):
        for message in ("", None):
            with self.subTest(message=message):
                self.assertEqual(detect_mode(message), "educador")


if __name__ == "__main__":
    unittest.main()
