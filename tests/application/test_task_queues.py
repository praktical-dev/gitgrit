"""Which worker runs what: every task's queue, the queues each Kamal role
serves, and that periodic tasks land where their worker is.

The core worker ('worker' role) serves standards and notifications; the
background worker ('background' role) serves graph. A task on a queue no
role serves would never run in production, so this is checked against
config/deploy.yml itself.
"""
from __future__ import annotations

import asyncio
import shlex
from pathlib import Path

import yaml
from django.conf import settings
from django.test import SimpleTestCase, TransactionTestCase
from procrastinate.contrib.django import app as procrastinate_app

from app import tasks
from tests.application.test_job_zombie_invariants import CleanProcrastinateTables, _job, _sql

CORE = ("standards", "notifications")
BACKGROUND = ("graph",)

EXPECTED = {
    "run_standards": "standards",
    "look_at_project_contents": "standards",
    "expire_stale_standard_runs": "standards",
    "run_scheduled_standards": "standards",
    "deliver_notification": "notifications",
    "send_email": "notifications",
    "post_team_alert": "notifications",
    "infer_project_dependencies": "graph",
    "find_llm_models": "graph",
    "guess_due_dependency_maps": "graph",
    "sync_delivery": "graph",
    "sync_due_deliveries": "graph",
    "snapshot_workspace_usage": "graph",
    "prune_plan_history": "graph",
    "recover_stalled_jobs": "standards",
}


def _app_tasks():
    return {t.name: t for t in procrastinate_app.tasks.values() if t.func.__module__ == tasks.__name__}


def _role_queues() -> dict[str, tuple[str, ...]]:
    deploy = yaml.safe_load((Path(settings.BASE_DIR) / "config" / "deploy.yml").read_text())
    roles = {}
    for name, role in deploy["servers"].items():
        cmd = shlex.split(role.get("cmd", ""))
        if "procrastinate" in cmd:
            queues = next(a.split("=", 1)[1] for a in cmd if a.startswith("--queues="))
            roles[name] = tuple(queues.split(","))
    return roles


class TaskQueueTests(SimpleTestCase):
    def test_every_task_is_on_its_queue(self):
        self.assertEqual({name: t.queue for name, t in _app_tasks().items()}, EXPECTED)

    def test_the_core_worker_serves_standards_and_notifications_and_the_background_one_graph(self):
        self.assertEqual(_role_queues(), {"worker": CORE, "background": BACKGROUND})

    def test_every_task_runs_on_exactly_one_worker_role(self):
        roles = _role_queues()
        for name, task in _app_tasks().items():
            with self.subTest(task=name):
                serving = [role for role, queues in roles.items() if task.queue in queues]
                self.assertEqual(len(serving), 1, f"{name} on {task.queue!r} is served by {serving}")

    def test_periodic_tasks_are_deferred_into_their_tasks_queue(self):
        # Every worker runs the periodic deferrer, but each tick is deferred
        # once (procrastinate_periodic_defers) and the job lands in its
        # task's queue, so only the worker serving that queue runs it.
        periodic = {p.task.name: p.task.queue for p in procrastinate_app.periodic_registry.periodic_tasks.values()}
        self.assertEqual(periodic, {
            "expire_stale_standard_runs": "standards",
            "run_scheduled_standards": "standards",
            "guess_due_dependency_maps": "graph",
            "snapshot_workspace_usage": "graph",
            "prune_plan_history": "graph",
            "sync_due_deliveries": "graph",
            "recover_stalled_jobs": "standards",
        })

    def test_the_background_worker_runs_one_job_at_a_time_with_a_memory_cap(self):
        deploy = yaml.safe_load((Path(settings.BASE_DIR) / "config" / "deploy.yml").read_text())
        background = deploy["servers"]["background"]
        self.assertIn("--concurrency 1", background["cmd"])
        self.assertEqual(background["options"]["memory"], "384m")
        self.assertNotIn("/var/run/docker.sock:/var/run/docker.sock", background["options"]["volume"])


class RecoveryCoversBothWorkersTests(CleanProcrastinateTables, TransactionTestCase):
    """``recover_stalled_jobs`` runs on the core worker but recovers a dead
    worker's jobs on every queue, the background worker's included."""

    def test_a_dead_workers_jobs_on_every_queue_are_requeued(self):
        ids = {}
        for queue, task in (("standards", "run_standards"), ("notifications", "deliver_notification"),
                            ("graph", "sync_delivery")):
            ids[queue] = _sql(
                "INSERT INTO procrastinate_jobs (queue_name, task_name, args, status) "
                "VALUES (%s, %s, '{}'::jsonb, 'doing') RETURNING id",
                [queue, task],
            )[0][0]

        recovered = asyncio.run(tasks.recover_stalled_jobs.func(timestamp=0))

        self.assertEqual(recovered, 3)
        for queue, job_id in ids.items():
            with self.subTest(queue=queue):
                self.assertEqual(_job(job_id)["status"], "todo")
