from __future__ import annotations

import logging

from django.db import connection, transaction
from procrastinate.exceptions import AlreadyEnqueued

logger = logging.getLogger(__name__)


class DependencyMapQueue:
    """Queues one project's guess on the background worker. A per-project
    ``queueing_lock`` coalesces a second request while one waits, and
    ``lock`` keeps two guesses of one project from running at once."""

    @staticmethod
    def enqueue(project_id, *, only_if_changed: bool = False) -> bool:
        """Queue a guess of ``project_id``; with ``only_if_changed`` the job
        first checks the default branch's head (rule 2). Returns False when
        one was already queued (coalesced). A forced guess marks the project
        queued at once; a scheduled check shows nothing until it guesses."""
        from app.domain.models import Project
        from app.tasks import infer_project_dependencies

        if not only_if_changed:
            Project.objects.filter(pk=project_id).update(deps_status=Project.DepsStatus.PENDING)
        try:
            # Savepoint: a duplicate-job unique violation must not abort the
            # caller's outer transaction.
            with transaction.atomic():
                infer_project_dependencies.configure(
                    lock=f"project:{project_id}",
                    queueing_lock=f"deps:{project_id}",
                ).defer(project_id=str(project_id), only_if_changed=only_if_changed)
        except AlreadyEnqueued:
            if not only_if_changed:
                # "Guess now" while a scheduled check waits: the waiting job
                # becomes a forced guess rather than being lost to the coalesce.
                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE procrastinate_jobs SET args = args || %s::jsonb "
                        "WHERE queueing_lock = %s AND status = 'todo'",
                        ['{"only_if_changed": false}', f"deps:{project_id}"],
                    )
            logger.debug("dependency guess already queued for project %s", project_id)
            return False
        return True
