"""Rules 2 and 3: what a standard's script must define and may use."""
import inspect
import sys
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from app.domain.standards import InvalidStandard, ProjectMethod, StandardCode

SANDBOX = str(Path(__file__).resolve().parents[3] / "sandbox_image")


def script(signature="project", body="return {}"):
    return StandardCode(f"def evaluate({signature}):\n    {body}\n")


class StandardCodeTests(SimpleTestCase):
    def refused(self, code, message):
        with self.assertRaisesMessage(InvalidStandard, message):
            code.check()

    def test_must_define_evaluate_taking_a_project(self):
        script().check()
        self.refused(StandardCode("def evaluate(project:"), "Syntax error in standard code")
        self.refused(StandardCode("x = 1"), "must define an evaluate(project) function")
        self.refused(script(""), "must accept at least one argument")

    def test_may_ask_for_what_exists_by_name(self):
        script("project, llm, log, evidence").check()
        script("project, *, evidence").check()
        self.refused(script("project, database"), "evaluate() asks for “database”")

    def test_a_parameter_with_a_default_is_its_own_business(self):
        script("project, limit=5").check()
        script("project, *, limit=5").check()

    def test_may_call_only_the_projects_methods(self):
        script(body="return project.list_files()").check()
        self.refused(script(body="return project.delete_files()"), "A project has no delete_files()")
        self.refused(script("repo", "return repo.delete_files()"), "A project has no delete_files()")

    def test_a_method_it_asks_about_first_is_let_in(self):
        script(body='return project.soon() if hasattr(project, "soon") else {}').check()

    def test_asking_for_the_llm_makes_it_an_ai_standard(self):
        self.assertTrue(script("project, llm").uses_llm)
        self.assertTrue(script("project, *, llm").uses_llm)
        self.assertFalse(script().uses_llm)
        self.assertFalse(StandardCode("def evaluate(project, llm:").uses_llm)


class ProjectMethodTests(SimpleTestCase):
    def test_the_sandbox_offers_exactly_these(self):
        with mock.patch.object(sys, "path", [SANDBOX, *sys.path]):
            from project_context import ProjectContext
        offered = {name for name, _ in inspect.getmembers(ProjectContext, inspect.isfunction) if name[0] != "_"}
        self.assertEqual(offered, set(ProjectMethod))

    def test_each_is_in_the_api_reference_authors_read(self):
        from app.application.project_service import _PROJECT_CONTEXT_API

        for method in ProjectMethod:
            with self.subTest(method=method):
                self.assertIn(f"### `project.{method}(", _PROJECT_CONTEXT_API)
