import unittest
from src.gaia.tools import ToolError, ToolRegistry, safe_calculate

class CalculatorTests(unittest.TestCase):
    def test_arithmetic_and_precedence(self):
        self.assertEqual(safe_calculate("125 * (48 + 12) / 5"), 1500)
        self.assertEqual(safe_calculate("2^5"), 32)
        self.assertEqual(safe_calculate("-3 + 10"), 7)

    def test_rejects_code_and_unsafe_expressions(self):
        for expression in ["__import__('os').system('id')", "open('/etc/passwd')", "1 / 0", "2 ** 1000", "(-2) ** 0.5", "x + 1"]:
            with self.subTest(expression=expression), self.assertRaises(ToolError):
                safe_calculate(expression)

    def test_registry_validates_names_and_arguments(self):
        registry = ToolRegistry()
        self.assertEqual(registry.execute("calculator", {"expression": "6 * 7"}), {"result": 42})
        with self.assertRaises(ToolError):
            registry.execute("shell", {"command": "whoami"})
        with self.assertRaises(ToolError):
            registry.execute("calculator", {"expression": "3", "extra": True})

    def test_current_time_is_utc(self):
        result = ToolRegistry().execute("get_current_time", {})
        self.assertEqual(result["timezone"], "UTC")
        self.assertTrue(result["utc"].endswith("+00:00"))

if __name__ == "__main__":
    unittest.main()
