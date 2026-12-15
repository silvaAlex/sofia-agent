import os
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from src.config import Settings


class SettingsTests(unittest.TestCase):
    def test_defaults_are_safe_and_independent_of_local_environment(self):
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings(_env_file=None)

        self.assertIsNone(settings.llm_api_key)
        self.assertEqual(settings.llm_provider, "openai")
        self.assertEqual(settings.llm_model, "gpt-4o-mini")
        self.assertEqual(settings.app_env, "dev")
        self.assertEqual(settings.log_level, "INFO")

    def test_canonical_environment_variables_are_loaded(self):
        with patch.dict(
            os.environ,
            {
                "LLM_API_KEY": "test-key",
                "LLM_PROVIDER": "openai",
                "LLM_MODEL": "gpt-4.1-mini",
                "APP_ENV": "test",
                "LOG_LEVEL": "DEBUG",
            },
            clear=True,
        ):
            settings = Settings(_env_file=None)

        self.assertEqual(settings.llm_api_key.get_secret_value(), "test-key")
        self.assertEqual(settings.llm_provider, "openai")
        self.assertEqual(settings.llm_model, "gpt-4.1-mini")
        self.assertEqual(settings.app_env, "test")
        self.assertEqual(settings.log_level, "DEBUG")
        self.assertNotIn("test-key", repr(settings))

    def test_legacy_api_key_and_model_names_remain_supported(self):
        with patch.dict(
            os.environ,
            {"API_KEY": "legacy-key", "MODEL_NAME": "legacy-model"},
            clear=True,
        ):
            settings = Settings(_env_file=None)

        self.assertEqual(settings.llm_api_key.get_secret_value(), "legacy-key")
        self.assertEqual(settings.llm_model, "legacy-model")

    def test_invalid_values_have_actionable_validation_errors(self):
        invalid_settings = (
            {"APP_ENV": "staging"},
            {"LOG_LEVEL": "TRACE"},
            {"LLM_PROVIDER": "anthropic"},
            {"LLM_MODEL": "   "},
        )
        for values in invalid_settings:
            with self.subTest(values=values), patch.dict(os.environ, values, clear=True):
                with self.assertRaises(ValidationError):
                    Settings(_env_file=None)


if __name__ == "__main__":
    unittest.main()
