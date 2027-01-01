"""Which runs get the AI stack, the limits they run under, and how many fit
in the sandbox memory budget at once."""
from django.test import SimpleTestCase

from app.domain.sandbox_runs import MemorySize, RunLimits, SandboxInput, SandboxLimits, SandboxMemoryBudget

PLAIN = "def evaluate(project):\n    return {'passed': True, 'score': 100}\n"
AI = "def evaluate(project, llm, log):\n    return {}\n"
ROLES = {"reasoning": {"model": "openai/gpt-x"}}


class SandboxInputTests(SimpleTestCase):
    def test_a_plain_standard_does_not_get_the_ai_roles(self):
        given = SandboxInput.for_standard({"platform": "github", "llm_roles": ROLES}, PLAIN)
        assert given.uses_llm is False
        assert "llm_roles" not in given.config
        assert given.config["platform"] == "github"

    def test_a_standard_asking_for_llm_gets_them(self):
        given = SandboxInput.for_standard({"llm_roles": ROLES}, AI)
        assert given.uses_llm is True
        assert given.config["llm_roles"] == ROLES

    def test_asking_for_llm_with_no_roles_still_counts_as_ai(self):
        """The sandbox then says no role is set up; the run is an AI run."""
        given = SandboxInput.for_standard({}, AI)
        assert given.uses_llm is True
        assert "llm_roles" not in given.config

    def test_the_callers_config_is_left_alone(self):
        config = {"llm_roles": ROLES}
        SandboxInput.for_standard(config, PLAIN)
        assert config == {"llm_roles": ROLES}


class MemorySizeTests(SimpleTestCase):
    def test_docker_sizes(self):
        assert MemorySize.megabytes("128m") == 128
        assert MemorySize.megabytes("1g") == 1024
        assert MemorySize.megabytes("512M") == 512
        assert MemorySize.megabytes("2gb") == 2048
        assert MemorySize.megabytes(300) == 300

    def test_rejects_nonsense(self):
        with self.assertRaises(ValueError):
            MemorySize.megabytes("lots")


class SandboxLimitsTests(SimpleTestCase):
    def test_ai_runs_get_the_ai_limits(self):
        limits = SandboxLimits(plain=RunLimits(128, 0.5, 30), ai=RunLimits(512, 0.5, 240))
        assert limits.for_run(uses_llm=True).memory_mb == 512
        assert limits.for_run(uses_llm=False).timeout_seconds == 30


class SandboxMemoryBudgetTests(SimpleTestCase):
    budget = SandboxMemoryBudget(1024)

    def test_runs_start_while_their_limit_fits(self):
        assert self.budget.admits(128, in_use_mb=896, running=7)
        assert not self.budget.admits(128, in_use_mb=960, running=7)

    def test_the_october_crash_cannot_repeat(self):
        """Four AI runs at 512 MB each took the 2 GB host down: a 1 GB budget
        holds two."""
        assert self.budget.admits(512, in_use_mb=512, running=1)
        assert not self.budget.admits(512, in_use_mb=1024, running=2)

    def test_a_run_bigger_than_the_budget_starts_alone(self):
        small = SandboxMemoryBudget(256)
        assert small.admits(512, in_use_mb=0, running=0)
        assert not small.admits(512, in_use_mb=128, running=1)

    def test_how_many_fit(self):
        assert self.budget.most_at_once(128) == 8
        assert self.budget.most_at_once(4096) == 1
