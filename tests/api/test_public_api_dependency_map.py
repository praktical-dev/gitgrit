"""The dependency-map setting over the public API: members read it with each
project's last guess; owners and admins change it and guess now."""
from unittest import mock

from model_bakery import baker

from app.application.dependency_map import DependencyMapSettings
from tests.api.test_public_api import PublicAPITestCase, make_oauth_token

QUEUE = "app.application.dependency_map.dependency_map_queue.DependencyMapQueue.enqueue"


class TestDependencyMap(PublicAPITestCase):
    def setUp(self):
        super().setUp()
        self.project = baker.make("app.Project", tenant=self.tenant, name="ledger-api", platform="github",
                                  deps_commit_sha="c0ffee", deps_model="claude-large")

    def _as_member(self):
        member = baker.make("app.User")
        baker.make("app.Membership", user=member, tenant=self.tenant, role="member")
        self.auth = {"Authorization": f"Bearer {make_oauth_token(member)}"}

    def test_a_member_reads_the_setting_and_the_last_guesses(self):
        self._as_member()
        body = self.get(f"{self.ws}/dependency-map/").json()
        assert body["enabled"] is True
        assert body["schedule"] == "0 3 * * *"
        assert body["model"] == "role:reasoning"
        assert body["next_run_at"]
        assert body["projects"][0]["commit"] == "c0ffee"
        assert body["projects"][0]["model"] == "claude-large"

    def test_an_owner_changes_it_by_preset(self):
        r = self.send("patch", f"{self.ws}/dependency-map/", {"schedule": "weekly", "time_zone": "Europe/Madrid"})
        assert r.status_code == 200, r.content
        assert r.json()["schedule"] == "0 3 * * 1"
        assert DependencyMapSettings.of(self.tenant).time_zone == "Europe/Madrid"

    def test_a_bad_value_is_400(self):
        assert self.send("patch", f"{self.ws}/dependency-map/", {"schedule": "soon"}).status_code == 400
        assert self.send("patch", f"{self.ws}/dependency-map/", {"model": "role:poetry"}).status_code == 400

    def test_guess_now_and_refused_while_off(self):
        with mock.patch(QUEUE) as enqueue:
            r = self.send("post", f"{self.ws}/dependency-map/guess-now/")
        assert r.status_code == 202 and r.json() == {"queued": 1}
        enqueue.assert_called_once_with(self.project.pk)
        self.send("patch", f"{self.ws}/dependency-map/", {"enabled": False})
        assert self.send("post", f"{self.ws}/dependency-map/guess-now/").status_code == 403

    def test_a_member_cannot_change_it(self):
        self._as_member()
        assert self.send("patch", f"{self.ws}/dependency-map/", {"enabled": False}).status_code == 403
        assert self.send("post", f"{self.ws}/dependency-map/guess-now/").status_code == 403
