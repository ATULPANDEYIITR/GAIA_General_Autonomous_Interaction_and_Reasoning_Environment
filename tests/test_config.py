import os
import unittest
from unittest.mock import patch
from src.gaia.config import ConfigurationError, Settings

class SettingsTests(unittest.TestCase):
    def test_local_mode_is_default(self):
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings.from_env()
        self.assertFalse(settings.remote_enabled)
        self.assertEqual(settings.host, "127.0.0.1")
        self.assertEqual(settings.port, 8000)

    def test_remote_mode_requires_both_key_and_model(self):
        with patch.dict(os.environ, {"GAIA_LLM_API_KEY": "test-key", "GAIA_LLM_MODEL": "test-model", "GAIA_API_TOKEN": "01234567890123456789012345678901"}, clear=True):
            self.assertTrue(Settings.from_env().remote_enabled)
        with patch.dict(os.environ, {"GAIA_LLM_API_KEY": "test-key"}, clear=True):
            with self.assertRaises(ConfigurationError):
                Settings.from_env()

    def test_rejects_weak_api_tokens(self):
        with patch.dict(os.environ, {"GAIA_API_TOKEN": "weak"}, clear=True):
            with self.assertRaises(ConfigurationError):
                Settings.from_env()

    def test_rejects_invalid_port_and_credential_url(self):
        with patch.dict(os.environ, {"GAIA_PORT": "70000"}, clear=True):
            with self.assertRaises(ConfigurationError):
                Settings.from_env()
        with patch.dict(os.environ, {"GAIA_LLM_BASE_URL": "https://user:secret@example.com/v1"}, clear=True):
            with self.assertRaises(ConfigurationError):
                Settings.from_env()

if __name__ == "__main__":
    unittest.main()
