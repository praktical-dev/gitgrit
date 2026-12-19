"""Synthetic history for the runtime dashboards, for local demos only.

Thirty days of standard runs in three made-up workspaces, two made-up
workers on two machines, and each machine's minute samples to go with them:

- days 30–25: runs from before run times were recorded ("not recorded");
- days 30–10: demo-worker-a with the old settings: one job at a time, one
  run at a time, every run loading the AI stack (about 14 s each) under a
  512 MB limit;
- day 10: demo-worker-a restarts with the new ones (a settings change): two
  jobs × four runs at once in a 1 GB budget, plain runs about 2.5 s under
  128 MB;
- day 8: demo-worker-b joins on a second machine with the same settings;
- day 3: demo-worker-b stops reporting (offline);
- four days ago, a burst of pushes in the afternoon while both machines ran
  out of CPU credits: steal climbs, runs slow down and the queue grows.

Waits, and which worker ran each run, are what a first-in-first-out queue
through each period's machines gives those arrivals
(``domain.runtimes.QueueReplay``). Everything it makes is
replaced on the next run. Refuses to run unless DEBUG is on.

    uv run python manage.py seed_runtime_demo
    uv run python manage.py seed_runtime_demo --clear
    uv run python manage.py seed_runtime_demo --session   # also print a signed-in session

The demo user (``runtime-demo``, a superuser who owns the three workspaces)
has no password. ``--session`` prints a session id for it: set it as the
``sessionid`` cookie on the local server to be signed in as that user.
"""
from __future__ import annotations

import math
import random
import secrets
from datetime import datetime, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from app.domain.models import (
    CommitCheck,
    HostSample,
    Membership,
    PlatformConnection,
    Project,
    Standard,
    StandardExecution,
    Tenant,
    Worker,
)
from app.domain.runtimes import ClusterConfig, QueueConfig, QueueReplay, ReplayRun

SLUG_PREFIX = "runtime-demo-"
HOST = "runtime-demo"  # the single host of earlier demo seeds
DEMO_USER = "runtime-demo"
DEMO_EMAIL = "runtime-demo@example.test"

WORKSPACES = {
    "Northwind Labs": ["storefront-web", "orders-api", "inventory-worker", "infra-live"],
    "Acme Payments": ["ledger-service", "checkout-gateway", "fraud-scoring"],
    "Tidewater Health": ["patient-portal", "records-sync", "analytics-pipeline"],
}
PLAIN_STANDARDS = ["README Exists", "License File", "No Secrets in File Contents",
                   "CI Runs a Security Scanner", "Dependabot Configured", "Contributing Guide"]
AI_STANDARDS = ["Changelog Explains Changes", "Pull Request Describes Its Risk"]
PLAIN_CODE = "def evaluate(project):\n    return {'passed': True, 'score': 100, 'message': 'ok'}\n"
AI_CODE = "def evaluate(project, llm):\n    return {'passed': True, 'score': 100, 'message': 'ok'}\n"

QUEUES = ["graph", "standards", "notifications"]
OLD_SETTINGS = {"concurrency": 1, "runs_per_job": 1, "memory_budget_mb": 1024,
                "plain": {"memory_mb": 512, "cpus": 0.5, "timeout_seconds": 240},
                "ai": {"memory_mb": 512, "cpus": 0.5, "timeout_seconds": 240},
                "runtime": "runsc", "queues": QUEUES, "vcpus": 2, "host_memory_mb": 1905, "version": "v0.26.0"}
NEW_SETTINGS = {**OLD_SETTINGS, "concurrency": 2, "runs_per_job": 4,
                "plain": {"memory_mb": 128, "cpus": 0.5, "timeout_seconds": 30}, "version": "v0.27.0"}
WORKER_PREFIX = "demo-worker-"


def most_sandboxes(settings: dict) -> int:
    return min(settings["concurrency"] * settings["runs_per_job"],
               max(1, settings["memory_budget_mb"] // settings["plain"]["memory_mb"]))


class Command(BaseCommand):
    help = "Seed synthetic runtime history for the runtime dashboards (local demos only)."

    def add_arguments(self, parser):
        parser.add_argument("--clear", action="store_true", help="Only remove what an earlier run made.")
        parser.add_argument("--seed", type=int, default=7, help="Random seed, for the same history each time.")
        parser.add_argument("--session", action="store_true", help="Print a session id signed in as the demo user.")

    def handle(self, *args, clear=False, seed=7, session=False, **options):
        if not settings.DEBUG:
            raise CommandError("seed_runtime_demo only runs with DEBUG on: it writes made-up history.")
        self.clear()
        if clear:
            self.stdout.write("Removed the runtime demo history.")
            return
        rng = random.Random(seed)
        now = timezone.now().replace(second=0, microsecond=0)
        user = self.demo_user()
        projects = self.workspaces(user)
        self.segments = self.workers(now)
        runs = self.runs(rng, now, projects)
        samples = self.samples(rng, now, runs)
        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(runs)} runs in {len(projects)} projects of {len(WORKSPACES)} workspaces, "
            f"two workers, and {samples} host samples. Demo user: {DEMO_USER} (superuser, no password)."
        ))
        if session:
            self.stdout.write(f"sessionid={self.session_for(user)}")

    @staticmethod
    def session_for(user) -> str:
        from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY
        from django.contrib.sessions.backends.db import SessionStore

        store = SessionStore()
        store[SESSION_KEY] = str(user.pk)
        store[BACKEND_SESSION_KEY] = "django.contrib.auth.backends.ModelBackend"
        store[HASH_SESSION_KEY] = user.get_session_auth_hash()
        store.create()
        return store.session_key

    def clear(self):
        Tenant.objects.filter(slug__startswith=SLUG_PREFIX).delete()
        HostSample.objects.filter(host=HOST).delete()
        HostSample.objects.filter(host__startswith=WORKER_PREFIX).delete()
        Worker.objects.filter(hostname__startswith=WORKER_PREFIX).delete()

    def demo_user(self):
        User = get_user_model()
        user, created = User.objects.get_or_create(username=DEMO_USER, defaults={"email": DEMO_EMAIL})
        user.is_superuser = user.is_staff = True
        if created:
            # Only once: a new unusable password would sign out its sessions.
            user.set_unusable_password()
        user.save()
        return user

    def workspaces(self, user):
        projects = []
        for name, project_names in WORKSPACES.items():
            slug = SLUG_PREFIX + name.lower().replace(" ", "-")
            tenant = Tenant.objects.create(name=name, slug=slug)
            Membership.objects.create(user=user, tenant=tenant, role=Membership.Role.OWNER)
            connection = PlatformConnection.objects.create(
                tenant=tenant, platform="github", display_name=f"{name} on GitHub", base_url="https://api.github.com",
            )
            standards = [Standard.objects.create(tenant=tenant, name=n, code=PLAIN_CODE) for n in PLAIN_STANDARDS]
            standards += [Standard.objects.create(tenant=tenant, name=n, code=AI_CODE) for n in AI_STANDARDS]
            for project_name in project_names:
                org = name.lower().split()[0]
                project = Project.objects.create(
                    tenant=tenant, platform_connection=connection, platform="github",
                    external_id=str(random.randint(10_000, 99_999)), name=f"{org}/{project_name}",
                    full_path=f"{org}/{project_name}",
                )
                project.standards.add(*standards)
                projects.append((project, standards))
        return projects

    def workers(self, now):
        """The demo workers, and the stretches of the period with the
        machines (worker, replay config) that took runs in each."""
        new_from, b_from, b_until = (now - timedelta(days=d) for d in (10, 8, 3))

        def worker(name, machine, started, last_seen, settings, stopped=None):
            return Worker.objects.create(
                hostname=WORKER_PREFIX + name, machine=f"demo-machine-{name}", pid=7,
                started_at=started, last_seen=last_seen, stopped_at=stopped, version=settings["version"],
                settings=settings,
            )

        a_old = worker("a", "a", now - timedelta(days=31), new_from, OLD_SETTINGS, stopped=new_from)
        a_new = worker("a", "a", new_from + timedelta(minutes=1), now, NEW_SETTINGS)
        b = worker("b", "b", b_from, b_until, NEW_SETTINGS)

        def machine(w):
            return (w, QueueConfig(w.settings["concurrency"] * w.settings["runs_per_job"], w.settings["memory_budget_mb"]))

        return [
            (now - timedelta(days=31), new_from, [machine(a_old)]),
            (new_from, b_from, [machine(a_new)]),
            (b_from, b_until, [machine(a_new), machine(b)]),
            (b_until, now + timedelta(days=1), [machine(a_new)]),
        ]

    def runs(self, rng, now, projects):
        start = now - timedelta(days=30)
        recorded_from = now - timedelta(days=25)
        new_from = now - timedelta(days=10)
        burst = (now - timedelta(days=4)).replace(hour=13, minute=0)
        burst_end = burst + timedelta(hours=3)

        pushes = []  # (queued at, project, standards)
        at = start
        while at < now:
            local = timezone.localtime(at)
            working = local.weekday() < 5 and 8 <= local.hour < 19
            rate = 0.35 if working else 0.03  # pushes per project per hour
            if burst <= at < burst_end:
                rate = 3.0
            for project, standards in projects:
                for _ in range(self.poisson(rng, rate / 6)):  # ten-minute steps
                    when = at + timedelta(seconds=rng.uniform(0, 600))
                    chosen = [s for s in standards if s.name not in AI_STANDARDS or rng.random() < 0.5]
                    pushes.append((when, project, chosen))
            at += timedelta(minutes=10)
        pushes.sort(key=lambda p: p[0])

        rows = []
        for when, project, standards in pushes:
            for standard in standards:
                is_ai = standard.name in AI_STANDARDS
                new = when >= new_from
                slow = 3.0 if burst <= when < burst_end else 1.0
                if is_ai:
                    seconds = max(8.0, rng.gauss(32 if new else 45, 10))
                    limit, peak = 512, rng.randint(170_000, 260_000)
                elif new:
                    seconds = max(0.8, rng.gauss(2.5, 0.8)) * slow
                    limit, peak = 128, rng.randint(12_000, 24_000)
                else:
                    seconds = max(6.0, rng.gauss(14, 2.5)) * slow
                    limit, peak = 512, rng.randint(190_000, 230_000)  # the AI stack loaded every run
                rows.append({"when": when, "project": project, "standard": standard, "ai": is_ai,
                             "seconds": seconds, "limit": limit, "peak": peak, "new": new})

        # Waits, and the worker that ran each: each stretch's runs through a
        # FIFO queue over its machines.
        for seg_start, seg_end, machines in self.segments:
            batch = [r for r in rows if seg_start <= r["when"] < seg_end]
            if not batch:
                continue
            origin = batch[0]["when"]
            replay = [ReplayRun((r["when"] - origin).total_seconds(), r["seconds"], r["limit"]) for r in batch]
            order = sorted(range(len(batch)), key=lambda i: replay[i].arrival)
            config = ClusterConfig(tuple(c for _, c in machines))
            placed = QueueReplay(config).schedule([replay[i] for i in order])
            for index, (wait, machine) in zip(order, placed):
                batch[index]["wait"] = wait
                batch[index]["worker"] = machines[machine][0]

        checks = {}
        executions = []
        created_at = StandardExecution._meta.get_field("created_at")
        check_created = CommitCheck._meta.get_field("created_at")
        created_at.auto_now_add = check_created.auto_now_add = False
        try:
            for row in rows:
                key = (row["project"].pk, row["when"])
                if key not in checks:
                    checks[key] = CommitCheck(project=row["project"], branch="main", commit_sha=secrets.token_hex(20),
                                              event_type="push", triggered_by="demo", created_at=row["when"])
            CommitCheck.objects.bulk_create(checks.values(), batch_size=2000)
            for row in rows:
                recorded = row["when"] >= recorded_from
                started = row["when"] + timedelta(seconds=row.get("wait", 0))
                status = rng.choices(["passed", "failed", "error"], weights=(80, 18, 2))[0]
                executions.append(StandardExecution(
                    project=row["project"], standard=row["standard"], standard_name=row["standard"].name,
                    event_type="push", status=status, score=100 if status == "passed" else 20,
                    commit_check=checks[(row["project"].pk, row["when"])], ref="main", created_at=row["when"],
                    duration_ms=round(row["seconds"] * 1000),
                    started_at=started if recorded else None,
                    uses_llm=row["ai"] if recorded else None,
                    memory_limit_mb=row["limit"] if recorded else None,
                    peak_memory_kb=row["peak"] if recorded else None,
                    cpu_ms=round(row["seconds"] * 1000 * rng.uniform(0.3, 0.5)) if recorded else None,
                    worker_id=row["worker"].pk if recorded else None,
                ))
            StandardExecution.objects.bulk_create(executions, batch_size=2000)
        finally:
            created_at.auto_now_add = check_created.auto_now_add = True
        self._rows = rows
        self._burst = (burst, burst_end)
        self._recorded_from = recorded_from
        return executions

    def samples(self, rng, now, executions):
        start = now - timedelta(days=30)
        minutes = int((now - start).total_seconds() // 60)
        workers = {w.pk: w for _, _, machines in self.segments for w, _ in machines}
        machines = sorted({w.machine for w in workers.values()})
        # Per machine: sandboxes and their memory at the start of each minute,
        # and the run-seconds spent in it; the queue is everyone's.
        running = {m: [0] * minutes for m in machines}
        in_use = {m: [0] * minutes for m in machines}
        run_seconds = {m: [0.0] * minutes for m in machines}
        waiting = [0] * minutes

        def offset(moment: datetime) -> float:
            return (moment - start).total_seconds() / 60

        def minutes_covering(begin: float, finish: float) -> range:
            return range(max(0, math.ceil(begin)), min(minutes, math.ceil(finish)))

        for row in self._rows:
            machine = row["worker"].machine
            queued = offset(row["when"])
            started = queued + row.get("wait", 0) / 60
            ended = started + row["seconds"] / 60
            for m in minutes_covering(queued, started):
                waiting[m] += 1
            for m in minutes_covering(started, ended):
                running[machine][m] += 1
                in_use[machine][m] += row["limit"]
            for m in range(max(0, math.floor(started)), min(minutes, math.floor(ended) + 1)):
                run_seconds[machine][m] += 60 * (min(ended, m + 1) - max(started, m))

        burst, burst_end = self._burst
        samples = []
        for m in range(minutes):
            at = start + timedelta(minutes=m)
            for worker in workers.values():
                end = worker.stopped_at or worker.last_seen
                if not (worker.started_at <= at <= end):
                    continue
                machine, config = worker.machine, worker.settings
                # Each sandbox may use half a CPU of the two: a minute of run time is 25%.
                busy = min(97.0, 4 + run_seconds[machine][m] * 25 / 60 + rng.uniform(-2, 3))
                steal = 0.0
                if burst <= at < burst_end:
                    progress = (at - burst).total_seconds() / (burst_end - burst).total_seconds()
                    steal = min(70.0, 15 + 60 * progress + rng.uniform(-5, 5))
                    busy = min(busy, 100 - steal)
                elif rng.random() < 0.02:
                    steal = rng.uniform(0, 4)
                used = round((880 if machine.endswith("a") else 760) + 0.35 * in_use[machine][m] + rng.uniform(-30, 30))
                samples.append(HostSample(
                    taken_at=at, host=worker.hostname, machine=machine, worker=worker,
                    cpu_busy_pct=round(max(0.0, busy), 1), cpu_steal_pct=round(steal, 1),
                    memory_total_mb=1905, memory_available_mb=max(60, 1905 - used),
                    sandboxes_running=running[machine][m], sandbox_memory_in_use_mb=in_use[machine][m],
                    sandbox_memory_budget_mb=config["memory_budget_mb"], most_sandboxes=most_sandboxes(config),
                    queue_waiting=waiting[m], oldest_waiting_seconds=None,
                    config={**config, "most_sandboxes": most_sandboxes(config)},
                ))
        HostSample.objects.bulk_create(samples, batch_size=5000)
        return len(samples)

    @staticmethod
    def poisson(rng, mean: float) -> int:
        count, threshold, product = 0, pow(2.718281828, -mean), rng.random()
        while product > threshold:
            count += 1
            product *= rng.random()
        return count
