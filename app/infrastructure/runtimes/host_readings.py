"""What the worker can read about its host. In a container ``/proc/stat`` and
``/proc/meminfo`` are the host's own (they are not namespaced), so the worker
container sees the whole VM. Where they are missing (a laptop), None."""

from __future__ import annotations

import os
import socket
from pathlib import Path

from app.domain.runtimes import CpuTimes


class HostReadings:
    def __init__(self, proc: str = "/proc") -> None:
        self.proc = Path(proc)

    def cpu_times(self) -> CpuTimes | None:
        text = self._read("stat")
        return CpuTimes.parse(text) if text else None

    def memory_mb(self) -> tuple[int | None, int | None]:
        """(total, available) in MB."""
        text = self._read("meminfo")
        if not text:
            return None, None
        values = {}
        for line in text.splitlines():
            name, _, rest = line.partition(":")
            parts = rest.split()
            if parts and parts[0].isdigit():
                values[name] = int(parts[0]) // 1024  # kB
        return values.get("MemTotal"), values.get("MemAvailable")

    @staticmethod
    def vcpus() -> int | None:
        return os.cpu_count()

    def machine_id(self) -> str:
        """The machine this process runs on: its boot id, which every
        container on the machine reads the same (``/proc/sys`` is not
        namespaced), else the hostname."""
        return self._read("sys/kernel/random/boot_id").strip() or socket.gethostname()

    def _read(self, name: str) -> str:
        try:
            return (self.proc / name).read_text()
        except OSError:
            return ""
