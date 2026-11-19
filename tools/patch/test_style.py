from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tests' / 'test_stylesheet_health.py'
text = '''"""The application stylesheet must stay parseable QSS."""
import unittest


class StyleSheetHealthTests(unittest.TestCase):
    def _styles(self):
        from alicat_console.ui import theme

        return {
            "GLASS_STYLE": theme.GLASS_STYLE,
            "POPUP_STYLE": theme.POPUP_STYLE,
            "TOOLTIP_QSS": theme.TOOLTIP_QSS,
        }

    def test_braces_balance(self):
        for name, css in self._styles().items():
            self.assertEqual(css.count("{"), css.count("}"), name)

    def test_no_hash_comments(self):
        # A '#' line is a Python-style comment, not QSS; Qt rejects the whole
        # sheet, which silently strips every card and pill in the window.
        for name, css in self._styles().items():
            for line in css.splitlines():
                stripped = line.strip()
                self.assertFalse(stripped.startswith("#"),
                                 f"{name}: QSS comment leaked: {stripped[:40]}")

    def test_the_sheet_starts_with_a_rule(self):
        css = self._styles()["GLASS_STYLE"]
        head = css.lstrip()
        self.assertTrue(head.startswith("*") or head.startswith("Q")
                        or head.startswith("/*"),
                        f"unexpected head: {head[:40]!r}")

    def test_core_selectors_survive(self):
        css = self._styles()["GLASS_STYLE"]
        for selector in ("sectionPanel", "statusStrip", "mainToolbar"):
            self.assertIn(selector, css)
'''
p.write_text(text, encoding='utf-8')
print('stylesheet test written')