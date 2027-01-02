"""What of a standard can be held against one file while it is being edited
(rule 7)."""
from app.domain.standards.local_rules.forbidden_pattern import ForbiddenPattern
from app.domain.standards.local_rules.local_rules import LocalRules

__all__ = ["ForbiddenPattern", "LocalRules"]
