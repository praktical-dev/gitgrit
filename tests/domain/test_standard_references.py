from django.test import SimpleTestCase

from app.domain.standard_references import InvalidReference, parse


class StandardReferencesTests(SimpleTestCase):
    def test_one_address_per_line_each_once(self):
        self.assertEqual(
            parse("https://example.com/a\n\n  http://example.com/b  \r\nhttps://example.com/a\n"),
            ["https://example.com/a", "http://example.com/b"],
        )
        self.assertEqual(parse(""), [])

    def test_only_web_addresses_become_links(self):
        for line in ("javascript:alert(1)", "example.com", "https://", "data:text/html,x", "http://[oops"):
            with self.subTest(line=line), self.assertRaises(InvalidReference):
                parse(line)
