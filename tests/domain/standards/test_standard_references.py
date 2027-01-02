from django.test import SimpleTestCase

from app.domain.standards import InvalidReference, StandardReferences


class StandardReferencesTests(SimpleTestCase):
    def test_one_address_per_line_each_once(self):
        self.assertEqual(
            StandardReferences.parse("https://example.com/a\n\n  http://example.com/b  \r\nhttps://example.com/a\n").to_list(),
            ["https://example.com/a", "http://example.com/b"],
        )
        self.assertEqual(StandardReferences.parse("").to_list(), [])

    def test_only_web_addresses_become_links(self):
        for line in ("javascript:alert(1)", "example.com", "https://", "data:text/html,x", "http://[oops"):
            with self.subTest(line=line), self.assertRaises(InvalidReference):
                StandardReferences.parse(line)
