from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StandardTestCase:
    """What a standard must answer for given files (rule 6). ``input`` is the
    project it is shown: what each ``ProjectMethod`` returns. ``expected``
    names only the parts of the result the case is about."""

    name: str
    input: dict = field(default_factory=dict)
    expected: dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> StandardTestCase:
        return cls(data.get("name", ""), data.get("input") or {}, data.get("expected") or {})

    def differences(self, returned: dict) -> dict[str, tuple]:
        """Each part that is not as expected: (expected, returned). Empty when
        the case holds."""
        return {
            part: (wanted, returned.get(part))
            for part, wanted in self.expected.items()
            if returned.get(part) != wanted
        }
