"""Rules 1 and 6: a whole standard, and its test cases."""
from types import SimpleNamespace

from django.test import SimpleTestCase

from app.domain.standards import InvalidStandard, StandardDefinition, StandardTestCase


def stored(**changes):
    return SimpleNamespace(**{
        "name": "Has a README", "code": "def evaluate(project):\n    return {}\n",
        "criteria": {"events": ["push"], "technologies": ["Docker"]},
        "test_cases": [{"name": "empty", "input": {"list_files": []}, "expected": {"passed": False}}],
        "references": ["https://example.com"],
    } | changes)


class StandardDefinitionTests(SimpleTestCase):
    def test_reads_anything_that_stores_one(self):
        definition = StandardDefinition.of(stored())
        definition.check()
        self.assertEqual(definition.filters.technology.technologies, ("Docker",))
        self.assertEqual(definition.test_cases[0].expected, {"passed": False})
        self.assertEqual(definition.references.to_list(), ["https://example.com"])

    def test_is_refused_for_its_code_or_its_filters(self):
        for broken in ({"code": "x = 1"}, {"criteria": {"technologies": ["Nope"]}}):
            with self.subTest(broken), self.assertRaises(InvalidStandard):
                StandardDefinition.of(stored(**broken)).check()


class StandardTestCaseTests(SimpleTestCase):
    def test_compares_only_what_the_case_is_about(self):
        case = StandardTestCase("no README", expected={"passed": False, "score": 0})
        self.assertEqual(case.differences({"passed": False, "score": 0, "message": "none"}), {})
        self.assertEqual(case.differences({"passed": True, "score": 0}), {"passed": (False, True)})
