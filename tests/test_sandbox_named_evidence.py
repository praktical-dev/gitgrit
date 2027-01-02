"""Evidence from the places a standard's findings name
(sandbox_image/named_evidence.py), as the entrypoint sends it back."""
import sys
from pathlib import Path

from django.test import SimpleTestCase

SANDBOX_DIR = str(Path(__file__).resolve().parents[1] / "sandbox_image")


class SandboxNamedEvidenceTests(SimpleTestCase):
    FILES = {"app/a.py": "import x\nx.get(url)\n\n", ".github/workflows/ci.yml": "on: push\n"}

    def setUp(self):
        if SANDBOX_DIR not in sys.path:
            sys.path.insert(0, SANDBOX_DIR)
        from evidence import EvidenceRecorder
        from named_evidence import NamedEvidence
        from project_context import ProjectContext
        from providers.mock import MockProvider

        self.project = ProjectContext(MockProvider("p", {"list_files": list(self.FILES), "get_file_content": self.FILES}))
        self.recorder = EvidenceRecorder(self.project)
        self.named = NamedEvidence(self.recorder, self.project)

    def cite(self, item, supports="fail"):
        self.assertTrue(self.named.record(item, supports))
        return self.recorder.to_list()

    def test_a_named_line_is_quoted(self):
        [item] = self.cite({"kind": "named", "text": "app/a.py:2: no timeout", "claim": "Calls can hang"})
        self.assertEqual((item["kind"], item["path"], item["start_line"], item["quote"]), ("quote", "app/a.py", 2, "x.get(url)"))
        self.assertEqual((item["claim"], item["supports"]), ("Calls can hang: no timeout", "fail"))

    def test_a_line_that_may_hold_a_secret_is_not_quoted(self):
        [item] = self.cite({"kind": "named", "text": "app/a.py:2: a key", "quote": False})
        self.assertEqual(item["kind"], "file_present")
        self.assertNotIn("x.get", str(item))

    def test_an_empty_line_or_one_past_the_end_cites_the_file(self):
        self.cite({"kind": "named", "text": "app/a.py:3: empty"})
        items = self.cite({"kind": "named", "text": "app/a.py:99: gone"})
        self.assertEqual([i["kind"] for i in items], ["file_present", "file_present"])

    def test_text_that_names_no_file_cites_what_was_read(self):
        self.project.get_file_content("app/a.py")
        self.assertEqual(self.cite({"kind": "named", "text": "SECURE_SSL_REDIRECT: not set"}), [])
        [item] = self.cite({"kind": "read", "claim": "Not set"})
        self.assertEqual((item["kind"], item["path"], item["claim"]), ("file_present", "app/a.py", "Read: Not set"))

    def test_the_files_read_are_left_out_when_something_better_is_there(self):
        self.project.get_file_content("app/a.py")
        self.cite({"kind": "named", "text": "app/a.py:2: no timeout"})
        self.assertEqual(len(self.cite({"kind": "read", "fallback": True})), 1)

    def test_a_missing_file_is_cited_in_any_case_and_folder(self):
        [item] = self.cite({"kind": "missing", "globs": ["codeowners"], "claim": "No owners"})
        self.assertEqual((item["kind"], item["path"]), ("file_absent", "*[Cc][Oo][Dd][Ee][Oo][Ww][Nn][Ee][Rr][Ss]"))
        self.assertEqual(item["scope"], "repository")

    def test_a_file_that_is_there_is_never_cited_as_missing(self):
        self.assertEqual(self.cite({"kind": "missing", "globs": ["ci.yml"]}), [])

    def test_other_items_are_left_to_the_recorder(self):
        self.assertFalse(self.named.record({"path": "app/a.py", "quote": "import x"}, "pass"))
