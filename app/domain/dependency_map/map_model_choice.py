from __future__ import annotations

from dataclasses import dataclass

from app.domain.dependency_map.invalid_map_setting import InvalidMapSetting

# The roles a workspace configures (``LLMRole.Name``), in the order offered.
ROLES = ("reasoning", "code")
DEFAULT_ROLE = "reasoning"


@dataclass(frozen=True)
class MapModelChoice:
    """Which model guesses (rule 4): one of the workspace's LLM roles, or one
    model of one of its providers. Exactly one of the two."""

    role: str = ""
    provider_id: str = ""
    model: str = ""

    def __post_init__(self):
        if self.role:
            if self.role not in ROLES:
                raise InvalidMapSetting(f"Unknown LLM role {self.role!r}: pick {' or '.join(ROLES)}.")
            if self.provider_id or self.model:
                raise InvalidMapSetting("Pick a role or a provider's model, not both.")
        elif not (self.provider_id and self.model):
            raise InvalidMapSetting("Pick a role, or a provider and one of its models.")

    @classmethod
    def default(cls) -> MapModelChoice:
        return cls(role=DEFAULT_ROLE)

    @classmethod
    def of_key(cls, key: str) -> MapModelChoice:
        """From a form or API value: ``role:<name>`` or
        ``model:<provider id>:<model>`` (a model name may hold colons)."""
        kind, _, rest = str(key or "").partition(":")
        if kind == "role" and rest:
            return cls(role=rest)
        if kind == "model":
            provider_id, _, model = rest.partition(":")
            return cls(provider_id=provider_id, model=model)
        raise InvalidMapSetting("Pick a model: role:<name> or model:<provider id>:<model>.")

    @property
    def key(self) -> str:
        return f"role:{self.role}" if self.role else f"model:{self.provider_id}:{self.model}"

    @property
    def is_role(self) -> bool:
        return bool(self.role)
