"""LLM providers and roles over the public API: owners and admins change
them, members read them, and a key never comes back out."""
from unittest.mock import patch

from model_bakery import baker

from app.domain.models import APIToken, LLMProvider, LLMRole
from app.infrastructure.llm_models import Discovery, ProbeResult
from tests.api.test_public_api import PublicAPITestCase, make_oauth_token

DISCOVER = "app.infrastructure.llm_models.discover"
TEST = "app.application.llm_providers.llm_provider_service.test_provider"


def _found(models, reason=""):
    """What discovery found; a reason comes from the models the key was refused."""
    refused = [ProbeResult(model="haiku", verdict=False, detail=reason)] if reason else []
    return Discovery(models=models, results=refused)


def queued_finds() -> list[str]:
    """The provider ids a find_llm_models job is waiting for."""
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("select args->>'provider_id' from procrastinate_jobs "
                       "where task_name = 'find_llm_models' and status = 'todo'")
        return [row[0] for row in cursor.fetchall()]


def run_find(provider_id, found):
    """Run the background job, as the background worker would."""
    from app.application.llm_providers import LLMModelDiscovery

    with patch(DISCOVER, return_value=found) as discover:
        LLMModelDiscovery.run(str(provider_id))
    return discover


class LLMAPITestCase(PublicAPITestCase):
    def as_role(self, role):
        user = baker.make("app.User")
        baker.make("app.Membership", user=user, tenant=self.tenant, role=role)
        self.auth = {"Authorization": f"Bearer {make_oauth_token(user)}"}

    def provider(self, **kw):
        fields = {"tenant": self.tenant, "provider_type": "anthropic", "display_name": "Anthropic",
                  "api_key": "sk-secret", "available_models": ["haiku", "sonnet"]}
        return baker.make("app.LLMProvider", **{**fields, **kw})


class TestProviders(LLMAPITestCase):
    def test_add_answers_at_once_and_finds_the_models_in_the_background(self):
        r = self.send("post", f"{self.ws}/llm/providers/", {"provider_type": "anthropic", "api_key": "sk-secret"})

        assert r.status_code == 201, r.content
        body = r.json()
        assert (body["display_name"], body["models"], body["models_status"]) == ("Anthropic", [], "finding")
        assert "sk-secret" not in r.content.decode()
        assert queued_finds() == [body["id"]]
        assert LLMProvider.objects.get().api_key == "sk-secret"

        discover = run_find(body["id"], _found(["haiku", "sonnet"]))

        discover.assert_called_once_with("anthropic", "", "sk-secret")
        body = self.get(f"{self.ws}/llm/providers/{body['id']}/").json()
        assert (body["models"], body["models_status"], body["models_note"]) == (["haiku", "sonnet"], "ready", "")
        assert body["models_checked_at"]

    def test_when_no_model_is_found_the_provider_says_why(self):
        self.provider()
        body = self.send("post", f"{self.ws}/llm/providers/", {"provider_type": "anthropic", "api_key": "k"}).json()
        run_find(body["id"], _found([], "Your credits are depleted"))

        body = self.get(f"{self.ws}/llm/providers/{body['id']}/").json()
        assert (body["display_name"], body["models"], body["models_status"], body["models_note"]) == (
            "Anthropic 2", [], "ready", "Your credits are depleted")

    def test_a_failed_look_still_ends_ready_with_the_reason(self):
        p = self.provider(models_status="finding")
        from app.application.llm_providers import LLMModelDiscovery

        with patch(DISCOVER, side_effect=RuntimeError("boom")):
            LLMModelDiscovery.run(str(p.pk))

        p.refresh_from_db()
        assert (p.models_status, p.models_note, p.available_models) == ("ready", "Could not look: boom", ["haiku", "sonnet"])

    def test_an_unknown_type_is_400(self):
        r = self.send("post", f"{self.ws}/llm/providers/", {"provider_type": "skynet", "api_key": "k"})
        assert r.status_code == 400

    def test_list_names_the_roles_using_each(self):
        p = self.provider()
        baker.make("app.LLMRole", tenant=self.tenant, provider=p, name="code", model="haiku")
        self.as_role("member")

        body = self.get(f"{self.ws}/llm/providers/").json()

        assert [(x["display_name"], x["roles"]) for x in body] == [("Anthropic", ["code"])]
        assert "sk-secret" not in str(body)

    def test_edit_changes_only_what_is_sent(self):
        p = self.provider(base_url="https://proxy.example.com")

        r = self.send("patch", f"{self.ws}/llm/providers/{p.pk}/", {"display_name": "Claude", "models": ["opus"]})

        assert r.status_code == 200
        p.refresh_from_db()
        assert (p.display_name, p.available_models, p.base_url, p.api_key) == (
            "Claude", ["opus"], "https://proxy.example.com", "sk-secret")

    def test_remove_clears_its_roles(self):
        p = self.provider()
        baker.make("app.LLMRole", tenant=self.tenant, provider=p, name="code", model="haiku")

        assert self.send("delete", f"{self.ws}/llm/providers/{p.pk}/").status_code == 204
        assert not LLMProvider.objects.exists() and not LLMRole.objects.exists()

    def test_test_answers_in_the_request_and_refresh_in_the_background(self):
        p = self.provider()
        with patch(TEST, return_value=True):
            assert self.send("post", f"{self.ws}/llm/providers/{p.pk}/test/").json() == {"ok": True}

        r = self.send("post", f"{self.ws}/llm/providers/{p.pk}/models/refresh/")

        assert r.status_code == 202
        assert r.json() == {"models_status": "finding", "status_url": f"{self.ws}/llm/providers/{p.pk}/"}
        assert self.get(f"{self.ws}/llm/providers/{p.pk}/").json()["models_status"] == "finding"
        run_find(p.pk, _found(["opus"]))
        p.refresh_from_db()
        assert (p.available_models, p.models_status) == (["opus"], "ready")

    def test_asking_twice_queues_one_job(self):
        p = self.provider()
        self.send("post", f"{self.ws}/llm/providers/{p.pk}/models/refresh/")
        self.send("post", f"{self.ws}/llm/providers/{p.pk}/models/refresh/")
        assert queued_finds() == [str(p.pk)]

    def test_members_and_workspace_tokens_cannot_change_providers(self):
        p = self.provider()
        self.as_role("member")
        assert self.send("post", f"{self.ws}/llm/providers/", {"provider_type": "openai", "api_key": "k"}).status_code == 403
        assert self.send("delete", f"{self.ws}/llm/providers/{p.pk}/").status_code == 403

        _, raw = APIToken.issue(name="ci", created_by=self.user, tenant=self.tenant)
        self.auth = {"Authorization": f"Bearer {raw}"}
        assert self.send("patch", f"{self.ws}/llm/providers/{p.pk}/", {"display_name": "x"}).status_code == 403

    def test_another_workspaces_provider_is_404(self):
        other = baker.make("app.LLMProvider", tenant=baker.make("app.Tenant"), provider_type="openai", api_key="k")
        assert self.send("delete", f"{self.ws}/llm/providers/{other.pk}/").status_code == 404


class TestRoles(LLMAPITestCase):
    def test_list_has_every_role_set_or_not(self):
        p = self.provider()
        baker.make("app.LLMRole", tenant=self.tenant, provider=p, name="reasoning", model="haiku")
        baker.make("app.LLMBudget", tenant=self.tenant, provider=p, model="haiku", period="month", input_limit=1)

        body = self.get(f"{self.ws}/llm/roles/").json()

        assert body == [
            {"role": "reasoning", "label": "Reasoning", "provider": {"id": str(p.pk), "name": "Anthropic"},
             "model": "haiku", "has_budget": True},
            {"role": "code", "label": "Code", "provider": None, "model": None, "has_budget": False},
        ]

    def test_set_and_clear_a_role(self):
        p = self.provider()

        r = self.send("put", f"{self.ws}/llm/roles/code/", {"provider_id": str(p.pk), "model": "sonnet"})
        assert r.status_code == 200
        assert (r.json()["model"], r.json()["has_budget"]) == ("sonnet", False)
        assert LLMRole.objects.get(name="code").model == "sonnet"

        assert self.send("delete", f"{self.ws}/llm/roles/code/").status_code == 204
        assert not LLMRole.objects.exists()

    def test_an_unknown_role_is_400_and_a_foreign_provider_404(self):
        p = self.provider()
        assert self.send("put", f"{self.ws}/llm/roles/poetry/", {"provider_id": str(p.pk), "model": "x"}).status_code == 400
        other = baker.make("app.LLMProvider", tenant=baker.make("app.Tenant"), provider_type="openai", api_key="k")
        assert self.send("put", f"{self.ws}/llm/roles/code/", {"provider_id": str(other.pk), "model": "x"}).status_code == 404

    def test_members_cannot_set_roles(self):
        p = self.provider()
        self.as_role("member")
        assert self.send("put", f"{self.ws}/llm/roles/code/", {"provider_id": str(p.pk), "model": "x"}).status_code == 403
