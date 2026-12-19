"""The sandbox limits in force, from ``settings.SANDBOX``."""

from __future__ import annotations

from django.conf import settings

from app.domain.sandbox_runs import MemorySize, RunLimits, SandboxLimits


def limits_in_force() -> SandboxLimits:
    """A plain run's and an AI run's limits (memory, CPUs, wall time)."""
    config = settings.SANDBOX
    return SandboxLimits(
        plain=RunLimits(MemorySize.megabytes(config["MEMORY_LIMIT"]), config["CPU_LIMIT"], config["TIMEOUT"]),
        ai=RunLimits(MemorySize.megabytes(config["LLM_MEMORY_LIMIT"]), config["CPU_LIMIT"], config["LLM_TIMEOUT"]),
    )
