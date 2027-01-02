from django.test import SimpleTestCase

from app.templatetags.text_tags import inline_code


class InlineCodeTests(SimpleTestCase):
    def test_backticks_become_code_and_html_stays_text(self):
        self.assertEqual(inline_code("Set `A = <b>`, not ` alone"), "Set <code>A = &lt;b&gt;</code>, not ` alone")
        self.assertEqual(inline_code("<script>"), "&lt;script&gt;")
        self.assertEqual(inline_code(None), "")
