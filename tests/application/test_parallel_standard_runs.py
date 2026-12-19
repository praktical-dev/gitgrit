"""A job's standards run several at once, each holding its memory limit in the
worker's sandbox budget, and each run records when its sandbox started,
whether it used AI, its limit and what it peaked at."""
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
import time
from unittest import mock

from django.test import TestCase, TransactionTestCase, override_settings
from django.conf import settings
from model_bakery import baker

from app import tasks
from app.domain.models import StandardExecution
from app.infrastructure.sandbox.memory_gate import SandboxMemoryGate
from tests.application.test_standard_runs import _mocked_runner
from tests.support import NoPlatformLookupsMixin

PLAIN = "def evaluate(project):\n    return {}\n"
AI = "def evaluate(project, llm):\n    return {}\n"
ROLES = {"reasoning": {"model": "openai/gpt-x", "provider_id": "p", "model_name": "gpt-x"}}


def result(peak_kb=14_000, cpu_ms=300):
    return {"passed": True, "score": 100, "message": "OK", "details": {},
            "resources": {"peak_memory_kb": peak_kb, "cpu_ms": cpu_ms}}


class _Job(NoPlatformLookupsMixin):
    def setUp(self):
        super().setUp()
        self.tenant = baker.make("app.Tenant")
        self.project = baker.make("app.Project", tenant=self.tenant)

    def execution(self, code=PLAIN, name="Readme"):
        standard = baker.make("app.Standard", tenant=self.tenant, code=code, name=name)
        return baker.make("app.StandardExecution", project=self.project, standard=standard,
                          standard_name=name, event_type="push", status=StandardExecution.Status.RUNNING)

    def run_job(self, executions):
        tasks.run_standards.func(project_id=str(self.project.pk), execution_ids=[str(e.pk) for e in executions])


class RecordedPerRunTests(_Job, TestCase):
    def test_a_plain_run_records_its_start_limit_and_peak_and_gets_no_ai(self):
        run = self.execution()
        seen = {}

        def sandbox(code, config):
            seen["config"] = config
            return result()

        with _mocked_runner(sandbox), mock.patch(
            "app.application.standard_engine.StandardEngine.build_input_config",
            return_value={"llm_roles": ROLES},
        ):
            self.run_job([run])
        run.refresh_from_db()
        assert "llm_roles" not in seen["config"]
        assert (run.uses_llm, run.memory_limit_mb, run.peak_memory_kb, run.cpu_ms) == (False, 128, 14_000, 300)
        assert run.started_at is not None and run.started_at >= run.created_at
        assert run.duration_ms is not None

    def test_a_run_records_the_worker_that_ran_it(self):
        from app.infrastructure.runtimes.worker_registry import WorkerRegistry

        run = self.execution()
        with _mocked_runner(lambda code, config: result()), \
                mock.patch.object(WorkerRegistry, "current_id", return_value="5f0c3c4e-0000-4000-8000-000000000001"):
            self.run_job([run])
        run.refresh_from_db()
        assert str(run.worker_id) == "5f0c3c4e-0000-4000-8000-000000000001"

    def test_an_ai_run_gets_the_roles_and_the_ai_limit(self):
        run = self.execution(code=AI)
        seen = {}

        def sandbox(code, config):
            seen["config"] = config
            return result()

        with _mocked_runner(sandbox), mock.patch(
            "app.application.standard_engine.StandardEngine.build_input_config",
            return_value={"llm_roles": ROLES},
        ), mock.patch("app.application.standard_engine.BudgetWatch.refusal", return_value=None):
            self.run_job([run])
        run.refresh_from_db()
        assert seen["config"]["llm_roles"] == ROLES
        assert (run.uses_llm, run.memory_limit_mb) == (True, 512)

    def test_a_sandbox_that_reports_no_resources_leaves_them_not_recorded(self):
        run = self.execution()
        with _mocked_runner([{"passed": True, "score": 100, "message": "OK", "details": {}}]):
            self.run_job([run])
        run.refresh_from_db()
        assert (run.peak_memory_kb, run.cpu_ms) == (None, None)
        assert run.uses_llm is False


@override_settings(SANDBOX={**settings.SANDBOX, "RUNS_PER_JOB": 4})
class ParallelJobTests(_Job, TransactionTestCase):
    def test_a_jobs_runs_go_at_once(self):
        runs = [self.execution(name=f"S{i}") for i in range(4)]
        at_once = {"now": 0, "most": 0}
        lock = threading.Lock()

        def sandbox(code, config):
            with lock:
                at_once["now"] += 1
                at_once["most"] = max(at_once["most"], at_once["now"])
            time.sleep(0.2)
            with lock:
                at_once["now"] -= 1
            return result()

        started = time.monotonic()
        with _mocked_runner(sandbox):
            self.run_job(runs)
        assert time.monotonic() - started < 0.7
        assert at_once["most"] > 1
        assert set(StandardExecution.objects.values_list("status", flat=True)) == {StandardExecution.Status.PASSED}

    def test_one_failing_run_does_not_leave_others_running(self):
        runs = [self.execution(name=f"S{i}") for i in range(3)]

        def sandbox(code, config):
            raise RuntimeError("sandbox exploded")

        with _mocked_runner(sandbox):
            with self.assertRaises(RuntimeError):
                self.run_job(runs)
        assert not StandardExecution.objects.filter(status=StandardExecution.Status.RUNNING).exists()


class MemoryGateTests(TestCase):
    """The gate is per machine: every process on it holds through the same
    directory, and a process that dies frees what it held."""

    def setUp(self):
        self.directory = tempfile.mkdtemp()

    def gate(self, budget):
        return SandboxMemoryGate(budget, self.directory)

    def test_runs_wait_until_their_limit_fits(self):
        gate = self.gate(256)
        order = []

        def third():
            with gate.hold(128):
                order.append("third")

        with gate.hold(128), gate.hold(128):
            waiting = threading.Thread(target=third)
            waiting.start()
            time.sleep(0.2)
            assert order == []
            assert gate.reading().in_use_mb == 256
        waiting.join(timeout=3)
        assert order == ["third"]

    def test_reading(self):
        gate = self.gate(1024)
        with gate.hold(512):
            reading = gate.reading()
        assert (reading.running, reading.in_use_mb, reading.budget_mb) == (1, 512, 1024)
        assert gate.reading().running == 0

    def test_two_processes_on_one_machine_share_the_budget(self):
        """Another worker process (or the old container during a deploy) on
        the same machine: what it holds counts against this one's budget."""
        script = (
            "import sys, time; sys.path.insert(0, %r)\n"
            "from app.infrastructure.sandbox.memory_gate import SandboxMemoryGate\n"
            "with SandboxMemoryGate(1024, %r).hold(768):\n"
            "    print('held', flush=True); time.sleep(30)\n"
        ) % (str(Path(__file__).resolve().parents[2]), self.directory)
        other = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True,
                                 env={**os.environ, "DJANGO_SETTINGS_MODULE": "gitgrit.settings_test"})
        try:
            assert other.stdout.readline().strip() == "held"
            gate = self.gate(1024)
            assert (gate.reading().running, gate.reading().in_use_mb) == (1, 768)
            started, held = [], []

            def start():
                hold = gate.hold(512)
                hold.__enter__()
                held.append(hold)  # keep it held until the test lets go
                started.append(True)

            waiting = threading.Thread(target=start)
            waiting.start()
            time.sleep(0.3)
            assert started == []  # 768 + 512 is over the 1 GB budget

            other.kill()  # dies holding: the kernel drops its lock
            other.wait()
            waiting.join(timeout=3)
            assert started == [True]
            assert gate.reading().in_use_mb == 512
            held[0].__exit__(None, None, None)
            assert gate.reading().in_use_mb == 0
        finally:
            other.kill()
