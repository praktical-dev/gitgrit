from __future__ import annotations

from app.domain.runtimes import RunRecord

_FIELDS = (
    "id", "created_at", "started_at", "duration_ms", "uses_llm", "memory_limit_mb", "peak_memory_kb",
    "cpu_ms", "standard_name", "status", "project_id", "project__name", "project__tenant__name",
    "commit_check__commit_sha",
)


class RunRecords:
    """Standard runs as ``RunRecord``s, read in one query."""

    @staticmethod
    def of(queryset) -> list[RunRecord]:
        return [
            RunRecord(
                queued_at=row["created_at"],
                started_at=row["started_at"],
                duration_ms=row["duration_ms"],
                uses_llm=row["uses_llm"],
                memory_limit_mb=row["memory_limit_mb"],
                peak_memory_kb=row["peak_memory_kb"],
                cpu_ms=row["cpu_ms"],
                standard=row["standard_name"],
                project=row["project__name"],
                workspace=row["project__tenant__name"],
                commit=row["commit_check__commit_sha"] or "",
                status=row["status"],
                execution_id=str(row["id"]),
                project_id=str(row["project_id"]),
            )
            for row in queryset.order_by("-created_at").values(*_FIELDS)
        ]
