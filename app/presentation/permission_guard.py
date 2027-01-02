"""Who may use a view: the role check in front of every change.

``@needs(Permission.X)`` goes on a view function, under ``@login_required``;
``NeedsPermission`` with ``permission = Permission.X`` on a class-based view,
after ``LoginRequiredMixin``. Both leave the permission on the view, so a test
can tell a guarded view from a forgotten one
(tests/presentation/test_every_change_is_guarded.py).
"""
from functools import wraps
from urllib.parse import urlsplit

from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme

from app.domain.workspace_permissions import Permission, refusal
from app.presentation.htmx import toast
from app.workspace_access import can


def needs(permission: Permission, *, to_change_only: bool = False, as_json: bool = False):
    """Refuse the view to anyone without ``permission``. With
    ``to_change_only``, reading it (GET) stays open to everyone. ``as_json``
    is for a view a script calls and reads as JSON: it is refused the same way."""

    def guard(view):
        @wraps(view)
        def guarded(request, *args, **kwargs):
            reading = request.method in ("GET", "HEAD", "OPTIONS")
            if not (to_change_only and reading) and not can(request, permission):
                return refuse(request, permission, as_json=as_json)
            return view(request, *args, **kwargs)

        guarded.permission = permission
        return guarded

    return guard


class NeedsPermission:
    """Class-based ``needs``: the whole view takes ``permission``."""

    permission: Permission

    def dispatch(self, request, *args, **kwargs):
        if not can(request, self.permission):
            return refuse(request, self.permission)
        return super().dispatch(request, *args, **kwargs)


def refuse(request, permission: Permission, *, as_json: bool = False):
    """Say no the way the request can show it: a toast over HTMX, JSON to a
    script, else back where they came from with the reason."""
    reason = refusal(permission) if request.tenant else "No active workspace."
    if request.headers.get("HX-Request"):
        response = HttpResponse(status=403)
        response["HX-Reswap"] = "none"
        return toast(response, reason, "error")
    if as_json:
        return JsonResponse({"error": reason}, status=403)
    messages.error(request, reason)
    return redirect(_back_from(request))


def _back_from(request) -> str:
    """The page the request came from, or the dashboard when that is unknown,
    another site, or the refused page itself."""
    referer = request.headers.get("Referer", "")
    here = url_has_allowed_host_and_scheme(
        referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    if here and urlsplit(referer).path != request.path:
        return referer
    return "dashboard"
