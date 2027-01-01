"""View tests for the LLM provider/role workspace settings screens."""
from unittest.mock import patch

import pytest
from django.test import TestCase, override_settings
from model_bakery import baker

# Render full pages without the manifest static storage (no collectstatic in tests).
NON_MANIFEST_STORAGES = {
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}

from app.domain.models import LLMProvider, LLMRole
from app.infrastructure.llm_models import Discovery, ProbeResult


def _found(models, results=()):
    return Discovery(list(models), list(results))

ADD_URL = "/tenants/llm/providers/add/"
DISCOVER = "app.infrastructure.llm_models.discover"


@pytest.mark.django_db
class TestLLMProviderViews(TestCase):
    def _admin(self):
        user = baker.make("app.User")
        tenant = baker.make("app.Tenant")
        baker.make("app.Membership", user=user, tenant=tenant, role="admin")
        self.client.force_login(user)
        return user, tenant

    def _member(self):
        user = baker.make("app.User")
        tenant = baker.make("app.Tenant")
        baker.make("app.Membership", user=user, tenant=tenant, role="member")
        self.client.force_login(user)
        return user, tenant

    def _provider(self, tenant, **kw):
        defaults = dict(
            tenant=tenant,
            provider_type="anthropic",
            display_name="Anthropic",
            available_models=["claude-opus-4"],
            enabled=True,
        )
        defaults.update(kw)
        return baker.make("app.LLMProvider", **defaults)

    def test_anonymous_redirects(self):
        resp = self.client.post(ADD_URL, {"provider_type": "anthropic", "api_key": "k"})
        assert resp.status_code == 302
        assert LLMProvider.objects.count() == 0

    def test_member_forbidden(self):
        self._member()
        resp = self.client.post(ADD_URL, {"provider_type": "anthropic", "api_key": "k"})
        assert resp.status_code == 302
        assert LLMProvider.objects.count() == 0

    def test_admin_adds_provider_and_its_row_finds_the_models_in_place(self):
        from app.application.llm_providers import LLMModelDiscovery

        self._admin()
        with patch(DISCOVER) as discover:
            resp = self.client.post(
                ADD_URL,
                {"provider_type": "anthropic", "display_name": "A", "api_key": "sk-x"}, follow=True,
            )
        discover.assert_not_called()  # in the request: never; the background worker looks
        provider = LLMProvider.objects.get()
        assert (provider.display_name, provider.provider_type, provider.models_status) == ("A", "anthropic", "finding")
        assert "Finding the models its key can use" in resp.content.decode()

        cell = self.client.get(f"/tenants/llm/providers/{provider.id}/models-status/").content.decode()
        assert "Finding models…" in cell and 'hx-trigger="every 2s"' in cell

        with patch(DISCOVER, return_value=_found(["claude-opus-4", "claude-sonnet-4"])):
            LLMModelDiscovery.run(str(provider.id))
        cell = self.client.get(f"/tenants/llm/providers/{provider.id}/models-status/").content.decode()
        assert "2 — fetch" in cell and "every 2s" not in cell
        provider.refresh_from_db()
        assert provider.available_models == ["claude-opus-4", "claude-sonnet-4"]

    def test_add_with_no_usable_models_explains_why(self):
        from app.application.llm_providers import LLMModelDiscovery

        self._admin()
        body = (
            'GeminiException - { "error": { "code": 402, "message": "Your prepayment '
            'credits are depleted. Please go to AI Studio." } }'
        )
        found = _found([], [ProbeResult("gemini-3.5-flash", False, 402, body)])
        self.client.post(ADD_URL, {"provider_type": "gemini", "api_key": "g"})
        provider = LLMProvider.objects.get()
        with patch(DISCOVER, return_value=found):
            LLMModelDiscovery.run(str(provider.id))
        cell = self.client.get(f"/tenants/llm/providers/{provider.id}/models-status/").content.decode()
        assert LLMProvider.objects.get().available_models == []
        assert "Your prepayment credits are depleted" in cell and "none found" in cell

    def test_fetch_answers_with_the_polling_cell(self):
        _, tenant = self._admin()
        provider = baker.make("app.LLMProvider", tenant=tenant, provider_type="anthropic", api_key="k",
                              available_models=["a"])
        with patch(DISCOVER) as discover:
            cell = self.client.post(f"/tenants/llm/providers/{provider.id}/fetch-models/").content.decode()
        discover.assert_not_called()
        assert "Finding models…" in cell and f'id="llm-models-{provider.id}"' in cell

    def test_add_requires_api_key(self):
        self._admin()
        with patch(DISCOVER, return_value=_found([])):
            resp = self.client.post(ADD_URL, {"provider_type": "anthropic", "api_key": ""})
        assert resp.status_code == 302
        assert LLMProvider.objects.count() == 0

    def test_add_rejects_invalid_type(self):
        self._admin()
        with patch(DISCOVER, return_value=_found([])):
            resp = self.client.post(ADD_URL, {"provider_type": "bogus", "api_key": "k"})
        assert resp.status_code == 302
        assert LLMProvider.objects.count() == 0

    def test_add_and_edit_say_what_a_provider_needs(self):
        _, tenant = self._admin()
        for kind, needs in {
            "azure": "needs a base URL", "openai_compatible": "needs a base URL", "vertex_ai": "service account",
        }.items():
            resp = self.client.post(ADD_URL, {"provider_type": kind, "api_key": "k"}, follow=True)
            assert needs in resp.content.decode(), kind
        assert LLMProvider.objects.count() == 0

        provider = baker.make("app.LLMProvider", tenant=tenant, provider_type="azure", api_key="k",
                              base_url="https://acme.openai.azure.com")
        resp = self.client.post(f"/tenants/llm/providers/{provider.id}/edit/", {"base_url": ""}, follow=True)
        assert "needs a base URL" in resp.content.decode()
        provider.refresh_from_db()
        assert provider.base_url == "https://acme.openai.azure.com"

    def test_remove_provider_cascades_roles(self):
        _, tenant = self._admin()
        provider = self._provider(tenant)
        LLMRole.objects.create(
            tenant=tenant, name="reasoning", provider=provider, model="claude-opus-4"
        )
        resp = self.client.post(
            f"/tenants/llm/providers/{provider.id}/remove/"
        )
        assert resp.status_code == 302
        assert LLMProvider.objects.count() == 0
        assert LLMRole.objects.count() == 0

    @override_settings(STORAGES=NON_MANIFEST_STORAGES)
    def test_settings_page_renders_llm_sections(self):
        _, tenant = self._admin()
        self._provider(tenant)
        resp = self.client.get("/tenants/settings/")
        assert resp.status_code == 200
        assert b"LLM Providers" in resp.content
        assert b"LLM Roles" in resp.content


@pytest.mark.django_db
class TestSetLLMRole(TestCase):
    def _admin(self):
        user = baker.make("app.User")
        tenant = baker.make("app.Tenant")
        baker.make("app.Membership", user=user, tenant=tenant, role="admin")
        self.client.force_login(user)
        return user, tenant

    def _provider(self, tenant, name="Anthropic"):
        return baker.make(
            "app.LLMProvider",
            tenant=tenant,
            provider_type="anthropic",
            display_name=name,
            available_models=["m1", "m2"],
            enabled=True,
        )

    def test_set_role_creates_assignment(self):
        _, tenant = self._admin()
        provider = self._provider(tenant)
        resp = self.client.post(
            "/tenants/llm/roles/reasoning/set/",
            {"provider_id": str(provider.id), "model": "m1"},
        )
        assert resp.status_code == 302
        role = LLMRole.objects.get(tenant=tenant, name="reasoning")
        assert role.provider_id == provider.id
        assert role.model == "m1"

    def test_set_role_is_idempotent_per_tenant_and_name(self):
        _, tenant = self._admin()
        p1 = self._provider(tenant, name="P1")
        p2 = self._provider(tenant, name="P2")
        self.client.post(
            "/tenants/llm/roles/reasoning/set/",
            {"provider_id": str(p1.id), "model": "m1"},
        )
        self.client.post(
            "/tenants/llm/roles/reasoning/set/",
            {"provider_id": str(p2.id), "model": "m2"},
        )
        roles = LLMRole.objects.filter(tenant=tenant, name="reasoning")
        assert roles.count() == 1
        assert roles.first().provider_id == p2.id

    def test_clearing_role_deletes_it(self):
        _, tenant = self._admin()
        provider = self._provider(tenant)
        LLMRole.objects.create(
            tenant=tenant, name="reasoning", provider=provider, model="m1"
        )
        resp = self.client.post(
            "/tenants/llm/roles/reasoning/set/", {"provider_id": ""}
        )
        assert resp.status_code == 302
        assert LLMRole.objects.filter(tenant=tenant, name="reasoning").count() == 0

    def test_invalid_role_name_rejected(self):
        _, tenant = self._admin()
        provider = self._provider(tenant)
        resp = self.client.post(
            "/tenants/llm/roles/bogus/set/",
            {"provider_id": str(provider.id), "model": "m1"},
        )
        assert resp.status_code == 302
        assert LLMRole.objects.count() == 0
