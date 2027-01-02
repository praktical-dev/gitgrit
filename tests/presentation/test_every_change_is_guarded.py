"""No change to a workspace goes without a role check.

Goes through every route. A web view is either guarded (``@needs`` or
``NeedsPermission``) or listed here with the reason it isn't; an API view says
what each of its changing methods takes. A new route fails this test until
someone decides who may use it.
"""
import re
from pathlib import Path

from django.test import SimpleTestCase

from app.domain.workspace_permissions import Permission
from app.presentation import web_urls
from app.presentation.api import urls as api_urls
from app.presentation.api.views import WorkspaceAPIView
from app.urls import urlpatterns as app_api_patterns

READS = {
    "home", "workspace_runtimes", "dashboard", "dashboard_ai_usage", "connect_agent",
    "tenant_settings", "workspace_usage", "llm_models_status",
    "project_list", "project_detail", "project_report", "project_report_json",
    "project_overview_health", "commit_files", "commit_file_raw", "commit_download",
    "schedule_preview", "project_delivery", "project_history", "project_commit_check",
    "stack_list", "stack_detail",
    "standard_list", "standard_detail", "standard_execution_detail", "standard_version_detail",
    "report_list", "report_detail", "report_copy",
    "evidence_proof", "evidence_file", "evidence_files", "project_badge",
    "marketplace_browse", "marketplace_explore", "marketplace_standard_preview", "uploaded_label_picture",
}
# Someone's own account, inbox, tour, tokens, feedback and invitations, and
# getting into or out of a workspace: no role in it is involved.
YOUR_OWN = {
    "access_request_status", "resend_confirmation", "no_workspace", "create_own_workspace",
    "request_join", "create_tenant", "switch_tenant", "workspace_switcher_list",
    "toggle_workspace_pin", "leave_workspace", "leave_support_view",
    "invitation", "accept_invitation", "decline_invitation",
    "accept_invitation_in_app", "decline_invitation_in_app",
    "tour_state", "move_on_in_tour", "end_tour", "spend_time_on_tour", "explain_ending_tour", "take_tour",
    "notification_panel", "notifications_mark_all_read", "notification_bell",
    "notification_open", "notification_mark_read", "notification_mark_unread",
    "profile", "disconnect_social", "update_time_zone", "time_zone_question",
    "create_personal_token", "revoke_personal_token", "submit_feedback", "feedback_history",
}
# For GitGrit's own superusers, which these check themselves.
SUPERUSERS = {
    "first_run_setup", "admin_dashboard", "admin_runtimes", "admin_tours", "admin_host_sizing",
    "access_request_list", "access_request_tab", "grant_superuser", "revoke_superuser",
    "approve_access_request", "reject_access_request", "refresh_map", "refresh_stack",
}
# The workspace's roster decides (app.domain.workspace_roles): it depends on
# who is being changed, not only on who asks.
ROSTER_DECIDES = {
    "invite_member", "resend_invitation", "revoke_invitation", "remove_member", "change_member_role",
    "approve_join_request", "decline_join_request", "delete_workspace",
}
# GitHub sends people back to these, so they answer in their own way; each
# checks MANAGE_CONNECTIONS itself (tests/presentation/test_github_app_*.py).
GITHUB_APP = {
    "github_app_install", "github_app_callback", "github_app_confirm", "github_app_choose",
    "github_app_install_new",
}
# Signed by the Git platform, not sent by a person.
WEBHOOKS = {"webhook-github", "webhook-github-marketplace", "webhook-gitlab"}

UNGUARDED = READS | YOUR_OWN | SUPERUSERS | ROSTER_DECIDES | GITHUB_APP | WEBHOOKS

CHANGING = ("post", "put", "patch", "delete")


def _routes(patterns):
    for pattern in patterns:
        if hasattr(pattern, "url_patterns"):
            yield from _routes(pattern.url_patterns)
        else:
            yield pattern


def _permission(callback):
    view_class = getattr(callback, "view_class", None)
    return getattr(callback, "permission", None) or getattr(view_class, "permission", None)


class WebRoutesTests(SimpleTestCase):
    def setUp(self):
        self.routes = list(_routes(web_urls.urlpatterns)) + list(_routes(app_api_patterns))

    def test_every_view_is_guarded_or_says_why_not(self):
        undecided = [
            r.name for r in self.routes if not _permission(r.callback) and r.name not in UNGUARDED
        ]
        self.assertEqual(undecided, [], "Say who may use these: @needs(Permission.…), or list them here.")

    def test_the_list_holds_only_unguarded_routes_that_exist(self):
        unguarded = {r.name for r in self.routes if not _permission(r.callback)}
        self.assertEqual(UNGUARDED - unguarded, set())


class APIRoutesTests(SimpleTestCase):
    def test_every_changing_method_says_what_it_takes(self):
        views = {
            r.callback.view_class
            for r in _routes(api_urls.urlpatterns)
            if issubclass(getattr(r.callback, "view_class", object), WorkspaceAPIView)
        }
        self.assertGreater(len(views), 20)
        undecided = [
            f"{view.__name__}.{method}"
            for view in views
            for method in CHANGING
            if hasattr(view, method) and method.upper() not in view.permissions
        ]
        self.assertEqual(sorted(undecided), [])

    def test_every_other_api_view_only_reads(self):
        """A view outside a workspace has no role to check, so it can't change anything."""
        others = {
            view
            for r in _routes(api_urls.urlpatterns)
            if (view := getattr(r.callback, "view_class", None)) and not issubclass(view, WorkspaceAPIView)
        }
        self.assertEqual([v.__name__ for v in others for m in CHANGING if hasattr(v, m)], [])


class TemplateFlagsTests(SimpleTestCase):
    def test_every_can_flag_in_a_template_is_a_permission(self):
        """Django renders a misspelt flag as false, which would hide the button from everyone."""
        known = {p.name.lower() for p in Permission}
        used = {
            (path.name, flag)
            for path in Path("app/templates").rglob("*.html")
            for flag in re.findall(r"\bcan\.(\w+)", path.read_text())
        }
        flags = {(name, flag) for name, flag in used if flag not in known}
        self.assertEqual(flags, set())
