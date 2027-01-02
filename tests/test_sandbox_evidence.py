"""Evidence recorded inside the sandbox (sandbox_image/evidence.py) and sent
back by the entrypoint, with what the run examined."""
from django.test import SimpleTestCase

from tests.test_sandbox_entrypoint import _load_entrypoint, _run_main

MOCK = {
    "platform": "mock",
    "project_id": "p1",
    "mock_data": {
        "list_files": ["Dockerfile", "README.md"],
        "get_file_content": {"Dockerfile": "FROM node:latest\nRUN npm ci\n", "README.md": "# hi\n"},
    },
}


class SandboxEvidenceTests(SimpleTestCase):
    def setUp(self):
        self.entrypoint = _load_entrypoint()

    def run_standard(self, code, config=MOCK):
        return _run_main(self.entrypoint, code, config)

    def test_recorded_evidence_comes_back_with_the_result(self):
        result = self.run_standard(
            "def evaluate(project, evidence):\n"
            "    project.list_files()\n"
            "    evidence.quote('Dockerfile', 1, claim='Unpinned base image')\n"
            "    evidence.present('README*', claim='Has a README')\n"
            "    evidence.absent('LICENSE*', claim='No license')\n"
            "    return {'passed': False, 'score': 0, 'message': 'x'}\n"
        )
        quote, present, absent = result["evidence"]
        self.assertEqual(quote["quote"], "FROM node:latest")  # read for the author
        self.assertEqual((quote["start_line"], quote["end_line"], quote["supports"]), (1, 1, "fail"))
        self.assertEqual((present["kind"], present["supports"]), ("file_present", "pass"))
        self.assertEqual((absent["kind"], absent["supports"]), ("file_absent", "fail"))
        self.assertEqual(result["examined"]["listed"], {"project": 2})
        self.assertIn("Dockerfile", result["examined"]["read"])

    def test_find_quotes_the_first_matching_line(self):
        result = self.run_standard(
            "def evaluate(project, evidence):\n"
            "    evidence.find('Dockerfile', 'npm ci', claim='Installs from the lockfile', supports='pass')\n"
            "    evidence.find('Dockerfile', 'yarn', claim='never recorded')\n"
            "    return {'passed': True, 'score': 100, 'message': 'x'}\n"
        )
        self.assertEqual(len(result["evidence"]), 1)
        found = result["evidence"][0]
        self.assertEqual((found["start_line"], found["start_column"], found["end_column"]), (2, 5, 11))

    def test_quoting_text_on_a_line_cites_its_exact_span(self):
        result = self.run_standard(
            "def evaluate(project, evidence):\n"
            "    evidence.quote('Dockerfile', 1, text='node:latest', claim='Unpinned')\n"
            "    evidence.span('Dockerfile', (1, 1), (1, 5), claim='A FROM line')\n"
            "    return {'passed': False, 'score': 0, 'message': 'x'}\n"
        )
        quoted, spanned = result["evidence"]
        self.assertEqual((quoted["start_column"], quoted["end_column"]), (6, 17))
        self.assertEqual(spanned["quote"], "FROM")

    def test_evidence_returned_in_the_result_is_kept(self):
        result = self.run_standard(
            "def evaluate(project):\n"
            "    return {'passed': True, 'score': 100, 'message': 'x', 'evidence': [\n"
            "        {'kind': 'file_present', 'path': 'README.md', 'supports': 'pass', 'claim': 'c'}, 'junk']}\n"
        )
        self.assertEqual([e["path"] for e in result["evidence"]], ["README.md"])

    def test_a_standard_without_evidence_sends_an_empty_list(self):
        result = self.run_standard("def evaluate(project):\n    return {'passed': True, 'score': 100, 'message': 'x'}\n")
        self.assertEqual(result["evidence"], [])

    def test_a_crashing_standard_keeps_what_it_recorded(self):
        result = self.run_standard(
            "def evaluate(project, evidence):\n"
            "    evidence.absent('LICENSE', claim='No license')\n"
            "    raise RuntimeError('boom')\n"
        )
        self.assertTrue(result["details"]["error"])
        self.assertEqual(len(result["evidence"]), 1)

    def test_model_citations_map_display_lines_to_file_lines(self):
        import sys

        sys.path.insert(0, str(self.entrypoint.__file__).rsplit("/", 1)[0])
        from evidence import EvidenceRecorder
        from project_context import LINE_WIDTH, ProjectContext
        from providers.mock import MockProvider

        long_line = "x" * (LINE_WIDTH * 2 + 10)
        provider = MockProvider("p", {"get_file_content": {"app.js": f"{long_line}\nconst secret = 1;\n"}})
        recorder = EvidenceRecorder(ProjectContext(provider))
        recorder.cite(
            {"path": "app.js", "start_line": 4, "quote": "const secret = 1;", "supports": "fail", "claim": "c"},
            display_lines=True,
        )
        cited = recorder.items[0]
        self.assertEqual((cited["start_line"], cited["end_line"]), (2, 2))
        self.assertEqual((cited["start_column"], cited["end_column"]), (1, 18))

        # a column inside a broken-up line becomes the line's own column
        recorder.cite(
            {"path": "app.js", "start_line": 2, "start_column": 3, "end_column": 5, "quote": "xx",
             "supports": "fail", "claim": "c"},
            display_lines=True,
        )
        self.assertEqual((recorder.items[1]["start_line"], recorder.items[1]["start_column"]), (1, LINE_WIDTH + 3))
