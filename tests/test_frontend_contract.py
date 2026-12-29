"""Static contract tests for the progressive-enhancement dashboard UI."""
from __future__ import annotations

import re
import unittest
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HTML_PATH = ROOT / "web" / "static" / "index.html"
JS_PATH = ROOT / "web" / "static" / "app.js"
THEME_PATH = ROOT / "web" / "static" / "theme.css"


class MarkupContractParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: list[str] = []
        self.stylesheets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        element_id = values.get("id")
        if element_id:
            self.ids.append(element_id)
        if tag == "link" and values.get("rel") == "stylesheet" and values.get("href"):
            self.stylesheets.append(str(values["href"]))


class FrontendContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = HTML_PATH.read_text(encoding="utf-8")
        cls.javascript = JS_PATH.read_text(encoding="utf-8")
        cls.theme_css = THEME_PATH.read_text(encoding="utf-8")
        cls.parser = MarkupContractParser()
        cls.parser.feed(cls.html)

    def test_document_ids_are_unique(self) -> None:
        duplicates = sorted({
            value for value in self.parser.ids if self.parser.ids.count(value) > 1
        })
        self.assertEqual(duplicates, [])

    def test_static_javascript_id_selectors_exist_in_markup(self) -> None:
        markup_ids = set(self.parser.ids)
        selectors = set(re.findall(r'\$\("#([A-Za-z][A-Za-z0-9_-]*)"\)', self.javascript))
        # The thinking indicator is created and removed dynamically by app.js.
        selectors.discard("thinking-indicator")
        missing = sorted(selectors - markup_ids)
        self.assertEqual(missing, [])

    def test_workspace_interaction_controls_are_present(self) -> None:
        required_ids = {
            "session-filter",
            "cycle-accent",
            "message-counter",
            "local-clock",
            "local-date",
            "message-input",
            "message-stream",
        }
        self.assertTrue(required_ids.issubset(set(self.parser.ids)))
        self.assertIn("/assets/theme.css", self.parser.stylesheets)

    def test_accent_palette_and_dynamic_ux_contracts_are_defined(self) -> None:
        for palette in ("aurora", "ember", "jade"):
            self.assertIn(f':root[data-accent="{palette}"]', self.theme_css)
        for behavior in (
            "function applyAccentPalette",
            "function updateLocalClock",
            "function updateComposerMetrics",
            "function copyResponse",
            'event.key === "/"',
        ):
            self.assertIn(behavior, self.javascript)

    def test_theme_layer_includes_accessible_responsive_states(self) -> None:
        self.assertIn(":focus-visible", self.theme_css)
        self.assertIn("@media(max-width:640px)", self.theme_css)
        self.assertIn("prefers-reduced-motion", self.theme_css)


if __name__ == "__main__":
    unittest.main()
