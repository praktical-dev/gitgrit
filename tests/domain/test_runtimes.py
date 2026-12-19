"""Runtime and wait numbers, hourly throughput, the what-if queue replay and
the sizing rules."""
from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from app.domain.runtimes import (
    CpuTimes,
    HostSampleRecord,
    HourlyThroughput,
    QueueConfig,
    QueueReplay,
    ReplayRun,
    RunRecord,
    RuntimeBreakdown,
    SizingAdvisor,
    Spread,
)

T0 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)


def run(start_after=0, wait=0, ms=1000, llm=False, standard="Readme", project="api", peak_kb=None):
    queued = T0 + timedelta(seconds=start_after)
    return RunRecord(
        queued_at=queued, started_at=queued + timedelta(seconds=wait), duration_ms=ms, uses_llm=llm,
        memory_limit_mb=512 if llm else 128, peak_memory_kb=peak_kb, standard=standard, project=project,
    )


def sample(busy=10.0, steal=0.0, in_use=0, budget=1024, waiting=0, available=800, minute=0, running=0, most=8):
    return HostSampleRecord(
        taken_at=T0 + timedelta(minutes=minute), cpu_busy_pct=busy, cpu_steal_pct=steal, memory_total_mb=1900,
        memory_available_mb=available, sandboxes_running=running, sandbox_memory_in_use_mb=in_use,
        sandbox_memory_budget_mb=budget, most_sandboxes=most, queue_waiting=waiting, config={},
    )


class SpreadTests(SimpleTestCase):
    def test_nearest_rank_numbers_that_occurred(self):
        spread = Spread.of([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
        assert (spread.count, spread.median, spread.p90, spread.max, spread.total) == (10, 5, 9, 10, 55)

    def test_nothing_recorded_is_empty_not_zero(self):
        spread = Spread.of([None, None])
        assert (spread.count, spread.median, spread.max) == (0, None, None)


class RunRecordTests(SimpleTestCase):
    def test_wait_and_finish(self):
        r = run(wait=30, ms=2500)
        assert r.wait_seconds == 30
        assert r.finished_at == T0 + timedelta(seconds=32.5)

    def test_not_recorded_stays_none(self):
        r = RunRecord(queued_at=T0, started_at=None, duration_ms=None, uses_llm=None)
        assert (r.wait_seconds, r.runtime_seconds, r.finished_at) == (None, None, None)


class RuntimeBreakdownTests(SimpleTestCase):
    def test_groups_biggest_total_first_and_counts_unrecorded(self):
        runs = [
            run(ms=1000, standard="Readme"),
            run(ms=9000, standard="Secrets"),
            run(ms=9000, standard="Secrets"),
            RunRecord(queued_at=T0, started_at=None, duration_ms=None, uses_llm=None, standard="Readme"),
        ]
        groups = RuntimeBreakdown.by(runs, lambda r: r.standard).groups
        assert [g.label for g in groups] == ["Secrets", "Readme"]
        assert (groups[0].runs, groups[0].runtime.total) == (2, 18)
        assert (groups[1].runs, groups[1].not_recorded) == (2, 1)

    def test_ai_label(self):
        assert RuntimeBreakdown.ai_label(run(llm=True)) == "AI"
        assert RuntimeBreakdown.ai_label(run(llm=False)) == "Not AI"
        assert RuntimeBreakdown.ai_label(RunRecord(queued_at=T0, started_at=None, duration_ms=None, uses_llm=None)) == "Not recorded"


class HourlyThroughputTests(SimpleTestCase):
    def test_counts_finished_runs_per_hour_with_empty_hours(self):
        runs = [run(start_after=60), run(start_after=120), run(start_after=2 * 3600 + 5)]
        hourly = HourlyThroughput.of(runs, T0, T0 + timedelta(hours=3))
        assert hourly.counts == [2, 0, 1]
        assert (hourly.min, hourly.max, hourly.total) == (0, 2, 3)
        assert hourly.average == 1


class QueueReplayTests(SimpleTestCase):
    def test_one_slot_queues_them(self):
        runs = [ReplayRun(0, 10, 128), ReplayRun(0, 10, 128), ReplayRun(0, 10, 128)]
        assert QueueReplay(QueueConfig(1, 1024)).waits(runs) == [0, 10, 20]

    def test_more_slots_run_them_together(self):
        runs = [ReplayRun(0, 10, 128)] * 3
        assert QueueReplay(QueueConfig(4, 1024)).waits(runs) == [0, 0, 0]

    def test_memory_holds_the_line_first_in_first_out(self):
        runs = [ReplayRun(0, 10, 512), ReplayRun(0, 10, 512), ReplayRun(1, 10, 128)]
        # 1 GB fits the two AI runs; the plain one waits for one of them.
        assert QueueReplay(QueueConfig(8, 1024)).waits(runs) == [0, 0, 9]

    def test_a_run_bigger_than_the_budget_runs_alone(self):
        runs = [ReplayRun(0, 10, 2048), ReplayRun(0, 10, 128)]
        assert QueueReplay(QueueConfig(4, 1024)).waits(runs) == [0, 10]

    def test_result_and_target(self):
        runs = [ReplayRun(0, 30, 128)] * 4
        result = QueueReplay(QueueConfig(1, 1024)).result(runs, target_seconds=60)
        assert result.wait.max == 90
        assert result.share_within_target == 0.75
        assert result.shares.within_quick == 0.25  # only the first started at once
        assert not result.meets(60)


class CpuTimesTests(SimpleTestCase):
    def test_busy_and_steal_between_two_readings(self):
        before = CpuTimes.parse("cpu  100 0 100 700 100 0 0 0 0 0\ncpu0 1 2 3")
        after = CpuTimes.parse("cpu  200 0 200 800 100 0 0 200 0 0")
        # 500 jiffies: 200 work, 100 idle, 200 stolen.
        assert after.busy_since(before) == (40.0, 40.0)

    def test_no_cpu_line(self):
        assert CpuTimes.parse("intr 1 2 3") is None


class SizingAdvisorTests(SimpleTestCase):
    def advise(self, samples=(), runs=(), replays=(), target=60):
        return SizingAdvisor(samples=tuple(samples), runs=tuple(runs), replays=tuple(replays),
                             plain_limit_mb=128, target_wait_seconds=target).hints()

    def titles(self, hints):
        return [h.title for h in hints]

    def test_cpu_bound_when_runs_waited_on_a_full_cpu(self):
        hints = self.advise(samples=[sample(busy=90, waiting=3)] * 3 + [sample(busy=10, waiting=1)] * 7)
        assert "CPU-bound" in self.titles(hints)

    def test_a_busy_cpu_with_nobody_waiting_is_not_cpu_bound(self):
        hints = self.advise(samples=[sample(busy=95)] * 10 + [sample(busy=10, waiting=1)] * 2)
        assert "CPU-bound" not in self.titles(hints)

    def test_half_an_hour_of_steal_says_throttled(self):
        samples = [sample(minute=m) for m in range(1000)]
        samples[400:440] = [sample(busy=20, steal=60, minute=m) for m in range(400, 440)]
        hint = next(h for h in self.advise(samples=samples) if h.title == "Throttled by the cloud")
        assert ("Highest steal", "60%") in hint.evidence
        assert any(label == "Longest stretch" and value.startswith("40 minutes") for label, value in hint.evidence)

    def test_a_few_stolen_minutes_are_not_throttling(self):
        samples = [sample(minute=m) for m in range(1000)]
        samples[400:405] = [sample(busy=20, steal=60, minute=m) for m in range(400, 405)]
        assert "Throttled by the cloud" not in self.titles(self.advise(samples=samples))

    def test_memory_full_with_idle_cpu_says_memory(self):
        hints = self.advise(samples=[sample(busy=20, in_use=1000, waiting=5)] * 3 + [sample(waiting=1)] * 7)
        assert "Waiting on memory, not CPU" in self.titles(hints)

    def test_memory_full_on_a_busy_cpu_is_not_a_memory_problem(self):
        hints = self.advise(samples=[sample(busy=95, in_use=1000, waiting=5)] * 3 + [sample(waiting=1)] * 7)
        assert "Waiting on memory, not CPU" not in self.titles(hints)

    def test_every_allowed_sandbox_busy_on_an_idle_host_says_the_configuration(self):
        """The old worker: one run at a time on a mostly idle host."""
        hints = self.advise(samples=[sample(busy=25, running=1, most=1, in_use=512, waiting=4)] * 8 + [sample()] * 20)
        hint = next(h for h in hints if h.title == "Held back by the configuration")
        assert ("Sandboxes allowed at once in those minutes", "1") in hint.evidence

    def test_peaks_far_under_the_limit_suggest_a_lower_limit(self):
        hints = self.advise(runs=[run(peak_kb=14 * 1024)] * 10)
        hint = next(h for h in hints if h.title.startswith("Plain runs use far less memory"))
        assert "about 32 MB" in hint.detail
        assert ("Peak memory, 90th percentile", "14 MB") in hint.evidence

    def test_waits_within_target(self):
        hints = self.advise(runs=[run(wait=5)] * 10)
        assert self.titles(hints) == ["Waits are within 60 s"]

    def test_the_wait_rule_shows_the_share_within_the_target_and_within_5_s(self):
        hints = self.advise(runs=[run(wait=2)] * 6 + [run(wait=8)] * 2 + [run(wait=40)] * 2, target=10)
        hint = next(h for h in hints if h.title.startswith("Waits are"))
        assert ("Started within 10 s / within 5 s", "80% / 60%") in hint.evidence

    def test_waits_over_target_name_the_smallest_replayed_config_that_meets_it(self):
        runs = [ReplayRun(0, 30, 128)] * 8
        replays = [QueueReplay(QueueConfig(s, b)).result(runs, 60) for s in (1, 2, 4, 8) for b in (1024, 2048)]
        hints = self.advise(runs=[run(wait=300)] * 10, replays=replays)
        hint = next(h for h in hints if h.title == "Waits are over 60 s")
        assert "4 at once, 1 GB" in hint.detail
        assert "estimate" in hint.detail.lower()


class WorkerSettingsTests(SimpleTestCase):
    def test_changes_are_described_setting_by_setting(self):
        from app.domain.runtimes import WorkerSettings

        before = WorkerSettings.from_dict({"worker_concurrency": 1, "runs_per_job": 1, "memory_budget_mb": 1024,
                                           "plain": {"memory_mb": 512, "cpus": 0.5, "timeout_seconds": 240}})
        after = WorkerSettings.from_dict({"concurrency": 2, "runs_per_job": 4, "memory_budget_mb": 1024,
                                          "plain": {"memory_mb": 128, "cpus": 0.5, "timeout_seconds": 30}})
        assert after.changes_from(before) == (
            "jobs at once 1 → 2", "runs per job 1 → 4", "plain runs 512 MB, 0.5 CPU, 240 s → 128 MB, 0.5 CPU, 30 s",
        )
        assert after.slots == 8
        assert after.changes_from(after) == ()


def worker(host, machine, *, started=0, seen=None, stopped=None, **settings):
    from app.domain.runtimes import WorkerRecord, WorkerSettings

    base = {"concurrency": 2, "runs_per_job": 4, "memory_budget_mb": 1024, "plain": {"memory_mb": 128},
            "vcpus": 2, "host_memory_mb": 2000, "version": "v1"}
    return WorkerRecord(
        id=host + str(started), hostname=host, machine=machine, started_at=T0 + timedelta(minutes=started),
        last_seen=T0 + timedelta(minutes=seen if seen is not None else 10_000),
        stopped_at=None if stopped is None else T0 + timedelta(minutes=stopped),
        settings=WorkerSettings.from_dict({**base, **settings}),
    )


class ClusterTests(SimpleTestCase):
    OFFLINE = timedelta(minutes=3)

    def test_status(self):
        now = T0 + timedelta(minutes=100)
        assert worker("a", "m", seen=99).status(now, self.OFFLINE) == "online"
        assert worker("a", "m", seen=90).status(now, self.OFFLINE) == "offline"
        assert worker("a", "m", seen=99, stopped=99).status(now, self.OFFLINE) == "stopped"

    def test_capacity_adds_machines_but_workers_on_one_machine_share_its_budget(self):
        from app.domain.runtimes import ClusterCapacity

        capacity = ClusterCapacity.of([worker("a", "m1"), worker("b", "m2"), worker("c", "m2")], 128)
        assert capacity.slots == 24
        assert capacity.budget_mb == 2048  # m2's two workers share one budget
        assert capacity.most_sandboxes == 8 + 8
        assert capacity.vcpus == 4
        assert [m.label for m in capacity.shared_machines] == ["b, c"]

    def test_workers_that_do_not_take_standards_add_nothing(self):
        from app.domain.runtimes import ClusterCapacity

        assert ClusterCapacity.of([worker("a", "m", queues=["notifications"])], 128).slots == 0

    def test_a_second_machine_halves_the_wait(self):
        from app.domain.runtimes import ClusterConfig

        runs = [ReplayRun(0, 10, 128)] * 4
        one = QueueReplay(QueueConfig(2, 1024)).waits(runs)
        two = QueueReplay(ClusterConfig((QueueConfig(2, 1024), QueueConfig(2, 1024)))).waits(runs)
        assert (max(one), max(two)) == (10, 0)

    def test_each_machine_holds_its_own_budget(self):
        from app.domain.runtimes import ClusterConfig

        runs = [ReplayRun(0, 10, 512)] * 4
        config = ClusterConfig((QueueConfig(8, 512), QueueConfig(8, 512)), name="Two small")
        assert QueueReplay(config).waits(runs) == [0, 0, 10, 10]
        assert config.label == "Two small: 8 at once, 512 MB + 8 at once, 512 MB"


class WorkerHistoryTests(SimpleTestCase):
    OFFLINE = timedelta(minutes=3)

    def changes(self, workers, now=10_000):
        from app.domain.runtimes import WorkerHistory

        return [(c.host, c.changes) for c in WorkerHistory(workers, self.OFFLINE)
                .changes(T0, T0 + timedelta(minutes=now))]

    def test_a_restart_with_other_settings_says_what_changed(self):
        workers = [worker("a", "m", started=0, seen=100, stopped=100, concurrency=1, runs_per_job=1),
                   worker("a", "m", started=101)]
        assert self.changes(workers) == [
            ("a", ("worker started (1 job × 1 runs, 1 GB budget)",)),
            ("a", ("jobs at once 1 → 2", "runs per job 1 → 4")),
        ]

    def test_a_restart_with_the_same_settings_is_no_change(self):
        workers = [worker("a", "m", started=0, seen=100, stopped=100), worker("a", "m", started=101)]
        assert len(self.changes(workers)) == 1

    def test_a_worker_that_went_quiet_is_offline(self):
        workers = [worker("a", "m1"), worker("b", "m2", started=10, seen=50)]
        assert self.changes(workers)[-1] == ("b", ("worker went offline (stopped reporting)",))


def job_sample(worker_id, jobs, *, waiting=0, minute=0, queues=("standards", "notifications"), concurrency=2):
    return HostSampleRecord(
        taken_at=T0 + timedelta(minutes=minute), cpu_busy_pct=10.0, cpu_steal_pct=0.0, memory_total_mb=1900,
        memory_available_mb=800, sandboxes_running=0, sandbox_memory_in_use_mb=0, sandbox_memory_budget_mb=1024,
        most_sandboxes=8, queue_waiting=waiting, host="box",
        config={"concurrency": concurrency, "queues": list(queues)}, jobs=tuple(jobs), worker=worker_id,
    )


class CoreAndBackgroundWorkerTests(SimpleTestCase):
    """A machine runs a core worker (standards, notifications) and a
    background one (graph): they are told apart, and only workers serving
    the same queues are flagged for sharing a machine."""

    OFFLINE = timedelta(minutes=3)

    def test_a_worker_without_the_standards_queue_is_background(self):
        assert worker("a", "m", queues=["graph"]).settings.role == "background"
        assert worker("a", "m", queues=["standards", "notifications"]).settings.role == "core"
        assert worker("a", "m").settings.role == "core"  # every queue

    def test_a_core_and_a_background_worker_on_one_machine_are_not_flagged(self):
        from app.domain.runtimes import ClusterCapacity

        capacity = ClusterCapacity.of(
            [worker("a", "m", queues=["standards", "notifications"]), worker("a", "m", queues=["graph"])], 128)
        assert capacity.shared_machines == ()
        assert capacity.slots == 8

    def test_two_core_workers_on_one_machine_still_are(self):
        from app.domain.runtimes import ClusterCapacity

        capacity = ClusterCapacity.of(
            [worker("a", "m", queues=["standards"]), worker("b", "m", queues=["standards", "notifications"])], 128)
        assert [m.label for m in capacity.shared_machines] == ["a, b"]

    def test_a_background_worker_starting_next_to_a_core_one_is_not_a_restart_of_it(self):
        from app.domain.runtimes import WorkerHistory

        workers = [worker("a", "m", started=0, queues=["standards", "notifications"]),
                   worker("a", "m", started=1, queues=["graph"], concurrency=1)]
        changes = [c.changes for c in WorkerHistory(workers, self.OFFLINE).changes(T0, T0 + timedelta(minutes=10))]
        assert changes == [("worker started (2 jobs × 4 runs, 1 GB budget)",),
                           ("worker started (background, 1 job at once, queues graph)",)]


class SlotTimeTests(SimpleTestCase):
    def test_slot_minutes_are_summed_by_job_type_per_worker(self):
        from app.domain.runtimes import SlotTime

        samples = [
            job_sample("core", [("run_standards", "standards"), ("deliver_notification", "notifications")], minute=0),
            job_sample("core", [("run_standards", "standards")], minute=1),
            job_sample("core", [], minute=2),
            job_sample("bg", [("infer_project_dependencies", "graph")], minute=0, queues=("graph",), concurrency=1),
            job_sample("bg", [("sync_delivery", "graph")], minute=1, queues=("graph",), concurrency=1),
        ]
        core, bg = SlotTime.of(tuple(samples)).workers

        assert (core.role, core.total, core.busy, core.idle) == ("core", 6, 3, 3)
        assert core.tasks[0] == ("run_standards", 2, 2 / 6)
        assert (bg.role, bg.total, bg.idle) == ("background", 2, 0)
        assert dict((t, n) for t, n, _ in bg.tasks) == {"infer_project_dependencies": 1, "sync_delivery": 1}

    def test_samples_that_did_not_record_jobs_are_left_out(self):
        from app.domain.runtimes import SlotTime

        old = HostSampleRecord(
            taken_at=T0, cpu_busy_pct=None, cpu_steal_pct=None, memory_total_mb=None, memory_available_mb=None,
            sandboxes_running=0, sandbox_memory_in_use_mb=0, sandbox_memory_budget_mb=0, most_sandboxes=None,
            queue_waiting=0, config={}, worker="w",
        )
        assert SlotTime.of((old,)).workers == ()


class CoreSlotTakenHintTests(SimpleTestCase):
    TITLE = "Standards waited while a core slot ran something else"

    def advise(self, samples):
        return [h for h in SizingAdvisor(samples=tuple(samples), runs=(), replays=(), plain_limit_mb=128,
                                         target_wait_seconds=10).hints() if h.title == self.TITLE]

    def test_standards_waiting_while_a_core_slot_ran_a_notification_is_flagged(self):
        hints = self.advise([
            job_sample("core", [("run_standards", "standards"), ("deliver_notification", "notifications")], waiting=3),
            job_sample("core", [("run_standards", "standards"), ("run_standards", "standards")], waiting=2, minute=1),
        ])
        assert len(hints) == 1
        assert hints[0].evidence[0] == ("Minutes with standards waiting", "1 of 2 had a core slot on other work")
        assert hints[0].evidence[1] == ("deliver_notification", "in a core slot for 1 of those minutes")

    def test_background_work_and_minutes_with_nothing_waiting_are_not(self):
        assert self.advise([
            job_sample("bg", [("infer_project_dependencies", "graph")], waiting=4, queues=("graph",), concurrency=1),
            job_sample("core", [("deliver_notification", "notifications")], waiting=0),
        ]) == []
