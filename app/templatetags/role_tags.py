"""Picking a workspace role, with what each one can do (app.domain.role_guide)."""
from uuid import uuid4

from django import template

from app.domain.role_guide import ABILITIES, RoleGuide

register = template.Library()


@register.inclusion_tag("components/role_picker.html")
def role_picker(choices, selected, label, button_class=""):
    """A form's ``role`` field: a menu of ``choices`` ((role, label) pairs)
    from least to most, each with what it can do. ``label`` names it for
    screen readers."""
    offered = {role for role, _ in choices}
    return {
        "guides": [guide for guide in RoleGuide.every() if guide.role in offered],
        "selected": RoleGuide.of(selected),
        "label": label,
        "button_class": button_class,
        "menu_id": f"role-menu-{uuid4().hex[:8]}",
    }


@register.inclusion_tag("components/role_comparison.html")
def role_comparison():
    """The table of every role, once per page that picks or shows one. It also
    gives the page's scripts what each role can do."""
    guides = RoleGuide.every()
    return {
        "guides": guides,
        "rows": [(a.text, [a.is_given_to(g.role) for g in guides]) for a in ABILITIES],
        "data": {g.role: {"label": g.label, "summary": g.summary, "abilities": g.abilities} for g in guides},
    }


@register.filter
def role_label(role):
    return RoleGuide.of(role).label


@register.filter
def role_summary(role):
    return RoleGuide.of(role).summary
