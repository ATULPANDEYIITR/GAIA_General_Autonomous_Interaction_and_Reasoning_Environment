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
        with patch.dict(
            os.environ,
            {
                "GAIA_LLM_API_KEY": "test-key",
                "GAIA_LLM_MODEL": "test-model",
                "GAIA_API_TOKEN": "01234567890123456789012345678901",
            },
            clear=True,
        ):
            self.assertTrue(Settings.from_env().remote_enabled)
        with patch.dict(os.environ, {"GAIA_LLM_API_KEY": "test-key"}, clear=True):
            with self.assertRaises(ConfigurationError):
                Settings.from_env()

    def test_rejects_weak_api_tokens(self):
        with patch.dict(os.environ, {"GAIA_API_TOKEN": "weak"}, clear=True):
            with self.assertRaises(ConfigurationError):
                Settings.from_env()

    def test_network_binding_requires_api_token(self):
        for host in ("0.0.0.0", "::", "192.0.2.10", "gaia.example.com"):
            with self.subTest(host=host), patch.dict(os.environ, {"GAIA_HOST": host}, clear=True):
                with self.assertRaisesRegex(ConfigurationError, "GAIA_API_TOKEN is required"):
                    Settings.from_env()

    def test_network_binding_accepts_strong_api_token(self):
        token = "01234567890123456789012345678901"
        with patch.dict(
            os.environ,
            {"GAIA_HOST": "0.0.0.0", "GAIA_API_TOKEN": token},
            clear=True,
        ):
            settings = Settings.from_env()
        self.assertEqual(settings.host, "0.0.0.0")
        self.assertEqual(settings.api_token, token)

    def test_loopback_ipv6_does_not_require_api_token(self):
        with patch.dict(os.environ, {"GAIA_HOST": "::1"}, clear=True):
            self.assertEqual(Settings.from_env().host, "::1")

    def test_audit_retention_is_configurable_and_bounded(self):
        with patch.dict(os.environ, {"GAIA_AUDIT_RETENTION": "2500"}, clear=True):
            self.assertEqual(Settings.from_env().audit_retention, 2500)
        for value in ("99", "1000001", "not-an-integer"):
            with self.subTest(value=value), patch.dict(os.environ, {"GAIA_AUDIT_RETENTION": value}, clear=True):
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
