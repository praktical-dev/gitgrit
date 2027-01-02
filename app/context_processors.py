from django.conf import settings

from app.application import invitations
from app.application.access import pending_access_request_count
from app.domain.notifications.inbox import Inbox
from app.domain.models import Membership, Tenant
from app.domain.workspace_permissions import Permission
from app.infrastructure import turnstile
from app.presentation.tours import TourGuide
from app.workspace_access import actor_of

# Users with this many workspaces or fewer get a plain list; above it the
# switcher shows a search box.
WORKSPACE_SEARCH_THRESHOLD = 4


def version_context(request):
    """Build-time version info baked into the Docker image. Used by the
    base template's footer to surface a "you're running commit X" link."""
    return {
        "git_sha": settings.GIT_SHA,
        "git_tag": settings.GIT_TAG,
        "git_sha_short": settings.GIT_SHA[:7] if settings.GIT_SHA else "",
        "github_repo_url": "https://github.com/praktical-dev/gitgrit",
    }


def _permissions(request) -> dict[str, bool]:
    """What the user may do in the active workspace, for hiding what they
    can't: ``{% if can.manage_standards %}``, one key per ``Permission``."""
    actor = actor_of(request)
    return {p.name.lower(): actor is not None and actor.can(p) for p in Permission}


def tenant_context(request):
    ctx = {
        "airgapped": settings.AIRGAPPED,
        "site_url": settings.SITE_URL,
        "docs_url": settings.DOCS_URL,
        "auth_provider_github_enabled": settings.AUTH_PROVIDER_GITHUB_ENABLED,
        "auth_provider_gitlab_enabled": settings.AUTH_PROVIDER_GITLAB_ENABLED,
        "auth_provider_google_enabled": settings.AUTH_PROVIDER_GOOGLE_ENABLED,
        "turnstile_site_key": settings.TURNSTILE_SITE_KEY if turnstile.enabled() else "",
    }

    if not hasattr(request, "user") or not request.user.is_authenticated:
        return ctx

    # Accepting happens on a full page load, so a lazy query is enough: the
    # banner only renders it.
    ctx["open_invitations"] = invitations.open_for(request.user)

    # The switcher's rows are lazy-loaded by workspace_switcher_list when the
    # dropdown opens, so pages only pay for a count here. A superuser can
    # switch into every workspace, so for them the count is every workspace.
    if request.user.is_superuser:
        workspace_count = Tenant.objects.count()
    else:
        workspace_count = Membership.objects.filter(user=request.user).count()
    ctx.update({
        "current_tenant": getattr(request, "tenant", None),
        "workspace_count": workspace_count,
        "show_workspace_search": workspace_count > WORKSPACE_SEARCH_THRESHOLD,
        "support_view": getattr(request, "tenant_is_support_view", False),
        "can": _permissions(request),
    })
    if request.user.is_superuser:
        ctx["pending_access_requests"] = pending_access_request_count()
    return ctx


def tour_context(request):
    """The member's guided tour on this page (``TourGuide``), or None. A
    callable: only the base page asks, so fragments pay nothing."""

    def guided_tour():
        guide = TourGuide.of(getattr(request, "membership", None))
        match = getattr(request, "resolver_match", None)
        return guide.on(match.url_name if match else "") if guide else None

    return {"guided_tour": guided_tour}


def notification_context(request):
    """Unread inbox count for the navbar bell, scoped to the active workspace."""
    tenant = getattr(request, "tenant", None)
    if not hasattr(request, "user") or not request.user.is_authenticated or tenant is None:
        return {}
    return {"unread_notifications": Inbox(request.user.pk, tenant.pk).unread_count()}
