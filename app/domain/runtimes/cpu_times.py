from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CpuTimes:
    """The host's cumulative CPU time counters, from the ``cpu`` line of
    ``/proc/stat`` (jiffies). Two readings a minute apart say how busy the
    CPUs were in that minute, and how much of it was **steal**: time the
    hypervisor gave to someone else. On a burstable instance (AWS t3) that has
    run out of CPU credits, steal is the throttling."""

    user: int
    nice: int
    system: int
    idle: int
    iowait: int
    irq: int
    softirq: int
    steal: int

    @classmethod
    def parse(cls, proc_stat: str) -> "CpuTimes | None":
        for line in proc_stat.splitlines():
            parts = line.split()
            if parts and parts[0] == "cpu":
                numbers = [int(p) for p in parts[1:9]] + [0] * 8
                return cls(*numbers[:8])
        return None

    @property
    def total(self) -> int:
        return self.user + self.nice + self.system + self.idle + self.iowait + self.irq + self.softirq + self.steal

    def busy_since(self, earlier: "CpuTimes") -> tuple[float, float] | None:
        """(busy %, steal %) of all CPU time since ``earlier``. Busy is time
        doing work (not idle, not waiting on disk, not stolen)."""
        elapsed = self.total - earlier.total
        if elapsed <= 0:
            return None
        idle = (self.idle - earlier.idle) + (self.iowait - earlier.iowait)
        steal = self.steal - earlier.steal
        busy = elapsed - idle - steal
        return round(100 * busy / elapsed, 1), round(100 * steal / elapsed, 1)
