from django.test import SimpleTestCase

from sandbox_image.llm_client import ToolResult


class ToolResultTests(SimpleTestCase):
    def test_text_goes_in_as_it_is(self):
        self.assertEqual(ToolResult('a: "b"\nשלום').text(100), 'a: "b"\nשלום')

    def test_other_values_are_compact_json(self):
        self.assertEqual(ToolResult({"name": "שלום", "n": [1, 2]}).text(100), '{"name":"שלום","n":[1,2]}')
        self.assertEqual(ToolResult(None).text(100), "null")

    def test_nothing_is_said_out_loud(self):
        self.assertEqual(ToolResult("").text(100), "(empty)")
        self.assertEqual(ToolResult([]).text(100), "(none)")

    def test_a_page_of_a_file_keeps_its_lines(self):
        page = {"path": "a.py", "total_lines": 9, "lines": ['1: x = "y"', "2:"], "next_start": 3}
        self.assertEqual(
            ToolResult(page).text(100), '{"path":"a.py","total_lines":9,"next_start":3}\n1: x = "y"\n2:'
        )

    def test_a_long_text_is_cut_with_a_way_on(self):
        text = ToolResult("x" * 150).text(100, hint="read it in pages")
        self.assertEqual(text, "x" * 100 + "\n…[truncated 50 chars; read it in pages]")

    def test_a_long_list_says_where_the_rest_is(self):
        files = ["a.md", "b.md", *[f"src/{i}.py" for i in range(30)], "tests/x.py", "z.md"]
        text = ToolResult(files).text(10, list_limit=25)
        self.assertEqual(
            text, "a.md\nb.md\nsrc/0.py\n…[31 more of 34 not shown, in: src/ (29), tests/ (1), top level (1)]"
        )

    def test_the_log_gets_a_summary(self):
        for value, summary in ((None, "null"), ("abc", "3 chars"), (["a"], "1 items"), ({"k": 1}, "1 keys"), (3, "int")):
            self.assertEqual(ToolResult(value).summary, summary)
