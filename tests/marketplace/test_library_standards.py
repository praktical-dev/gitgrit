"""Every standard in the marketplace library does what it says.

Each one runs here on its own test cases, through the sandbox's own
``ProjectContext`` and mock provider, and must survive files that are empty,
broken or not what their name promises: a standard that crashes counts as an
error on a customer's project."""
import inspect
import json
import re
import sys
from pathlib import Path
from unittest import mock

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase

from app.application.marketplace_library import MarketplaceLibrary, label_catalogue
from app.domain.standards import StandardDefinition, StandardTestCase

SANDBOX = str(Path(__file__).resolve().parents[2] / "sandbox_image")
FRAMEWORKS = {
    "SOC 2", "ISO 27001", "NIST SSDF", "OWASP Top 10", "OWASP API", "OWASP CI/CD", "CWE", "OpenSSF Scorecard",
    "Kubernetes PSS", "CIS Docker", "GDPR", "SLSA", "WCAG",
}


class LibraryStandardTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.library = MarketplaceLibrary()
        with mock.patch.object(sys, "path", [SANDBOX, *sys.path]):
            from evidence import EvidenceRecorder
            from named_evidence import NamedEvidence
            from project_context import ProjectContext
            from providers.mock import MockProvider
        cls.recorder, cls.named = EvidenceRecorder, NamedEvidence
        cls.context = staticmethod(lambda data: ProjectContext(MockProvider("test", data)))

    def run_standard(self, standard, data):
        """Its result, with the evidence as the sandbox's entrypoint sends it."""
        scope = {}
        exec(compile(standard.code, standard.slug, "exec"), scope)
        project = self.context(data)
        recorder = self.recorder(project)
        evaluate = scope["evaluate"]
        asks = "evidence" in inspect.signature(evaluate).parameters
        result = evaluate(project, evidence=recorder) if asks else evaluate(project)
        for item in result.pop("evidence", []):
            if not self.named(recorder, project).record(item, "fail" if result.get("passed") is False else "pass"):
                recorder.cite(item)
        return {**result, "evidence": recorder.to_list()}

    def assertAnswers(self, result):
        """Passed or failed with a score, or nothing to check."""
        if result.get("applicable") is False:
            self.assertNotIn("score", result)
            return
        self.assertIsInstance(result["passed"], bool)
        self.assertTrue(0 <= result["score"] <= 100, result)

    def test_every_standard_keeps_the_rules(self):
        for standard in self.library.standards:
            with self.subTest(standard=standard.slug):
                StandardDefinition.of(standard).check()

    def test_every_case_gives_what_it_expects(self):
        for standard in self.library.standards:
            with self.subTest(standard=standard.slug):
                for case in standard.test_cases:
                    with self.subTest(standard=standard.slug, case=case["name"]):
                        result = self.run_standard(standard, case["input"])
                        differences = StandardTestCase.from_dict(case).differences(result)
                        self.assertEqual(differences, {}, f"{standard.slug}: {case['name']}: {result}")

    def test_every_result_is_one_gitgrit_can_show(self):
        for standard in self.library.standards:
            with self.subTest(standard=standard.slug):
                for case in standard.test_cases:
                    result = self.run_standard(standard, case["input"])
                    self.assertAnswers(result)
                    self.assertTrue(result["message"].strip())
                    self.assertNotIn("\n", result["message"])
                    json.dumps(result)
                    if result.get("passed") is False:
                        self.assertLess(result["score"], 90, "a failure must not read as a good score")

    def test_every_standard_is_shown_passing_and_failing(self):
        for standard in self.library.standards:
            with self.subTest(standard=standard.slug):
                outcomes = {case["expected"].get("passed") for case in standard.test_cases}
                self.assertLessEqual({True, False}, outcomes)
                checked = [r for c in standard.test_cases if (r := self.run_standard(standard, c["input"])).get("passed")
                           and not r["details"].get("skipped")]
                self.assertTrue(checked, "no case passes the check itself")

    def test_no_standard_crashes_on_files_it_did_not_expect(self):
        contents = ["", "\n", "{", "[]", "null", "42", "a: [1\n b", "- 1\n- 2\n", "key: value\n", '{"a": null}', "\x00", "FROM", "---\n---\n"]
        # Objects whose parts Helm fills in, or that hold something else.
        contents += [f"apiVersion: v1\nkind: {kind}\nmetadata: {part}\nspec: {part}\njobs: {part}\nservices: {part}\n"
                     for kind in ("Deployment", "CronJob", "Pod", "Service") for part in ("x", "[x]", "{template: x, jobTemplate: x, containers: x}", "{template: {spec: x}}")]
        for standard in self.library.standards:
            with self.subTest(standard=standard.slug):
                paths = {p for case in standard.test_cases for p in case["input"].get("list_files", [])}
                paths |= {p for case in standard.test_cases for p in case["input"].get("get_file_content", {})}
                for content in contents:
                    with self.subTest(standard=standard.slug, content=content):
                        data = {"list_files": sorted(paths), "get_file_content": dict.fromkeys(paths, content)}
                        self.assertAnswers(self.run_standard(standard, data))
                with self.subTest(standard=standard.slug, content="unreadable"):
                    self.assertAnswers(self.run_standard(standard, {"list_files": sorted(paths)}))
                with self.subTest(standard=standard.slug, content="empty repository"):
                    empty = {"list_files": [], "get_contributors": [], "get_metadata": {}, "get_languages": {}}
                    self.assertAnswers(self.run_standard(standard, empty))

    def test_every_standard_says_what_a_team_needs_to_adopt_it(self):
        names = [s.name for s in self.library.standards]
        self.assertEqual(len(names), len(set(names)), "two standards share a name")
        for standard in self.library.standards:
            with self.subTest(standard=standard.slug):
                self.assertTrue(standard.description and standard.remediation, "needs a description and a fix")
                self.assertTrue(standard.suggested_labels and standard.references, "needs labels and a reference")
                self.assertLessEqual(set(standard.controls), FRAMEWORKS)

    def test_every_label_is_in_the_catalogue_and_used(self):
        used = {label for s in self.library.standards for label in s.suggested_labels}
        self.assertEqual(used, {label.name for label in label_catalogue().labels})

    def test_every_picture_named_exists_and_every_picture_is_named(self):
        pictured = label_catalogue().pictured
        for label in pictured:
            with self.subTest(label=label.name):
                found = finders.find(label.picture_path)
                self.assertTrue(found, label.picture_path)
        self.assertEqual({p.name for p in Path(found).parent.iterdir()}, {label.picture for label in pictured})

    def test_every_pack_lists_standards_of_the_library(self):
        slugs = {s.slug for s in self.library.standards}
        for pack in self.library.packs:
            with self.subTest(pack=pack["slug"]):
                self.assertTrue(pack["standards"])
                self.assertLessEqual(set(pack["standards"]), slugs)

    def test_a_standard_carries_only_the_helpers_it_uses(self):
        for standard in self.library.standards:
            with self.subTest(standard=standard.slug):
                defined = re.findall(r"^def (\w+)", standard.code, re.M)
                for name in defined:
                    if name != "evaluate":
                        self.assertGreater(len(re.findall(rf"\b{name}\b", standard.code)), 1, f"{name} is never used")
