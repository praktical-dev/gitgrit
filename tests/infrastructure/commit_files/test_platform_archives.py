"""How each platform hands over a commit's archive and its files' ids."""
from unittest import mock

import requests
from django.test import SimpleTestCase

from app.infrastructure.incomplete_tree import IncompleteTree
from app.infrastructure.platform_client import GitHubClient, GitLabClient

GET = "app.infrastructure.platform_client.requests.get"


def answer(status=200, body=None):
    response = mock.MagicMock(status_code=status, raw=mock.sentinel.stream)
    response.json.return_value = body
    response.__enter__.return_value = response
    return response


def connection(base_url):
    given = mock.Mock(base_url=base_url)
    given.get_access_token.return_value = "t"
    return given


class PlatformArchiveTests(SimpleTestCase):
    github = property(lambda self: GitHubClient(connection("https://api.github.com")))
    gitlab = property(lambda self: GitLabClient(connection("https://gitlab.example.com")))

    def test_github(self):
        with mock.patch(GET, return_value=answer()) as get, self.github.open_archive("acme/shop", "abc") as stream:
            self.assertIs(stream, mock.sentinel.stream)
        self.assertEqual(get.call_args.args, ("https://api.github.com/repos/acme/shop/tarball/abc",))
        tree = {"tree": [{"path": "a", "type": "blob", "sha": "1"}, {"path": "d", "type": "tree", "sha": "2"}]}
        with mock.patch(GET, return_value=answer(body=tree)):
            self.assertEqual(self.github.get_file_ids("acme/shop", "abc"), {"a": "1"})
        with mock.patch(GET, return_value=answer(body={**tree, "truncated": True})), self.assertRaises(IncompleteTree):
            self.github.get_file_ids("acme/shop", "abc")

    def test_gitlab_never_follows_a_redirect_with_its_token(self):
        with mock.patch(GET, return_value=answer()) as get, self.gitlab.open_archive("acme/shop", "abc"):
            pass
        self.assertFalse(get.call_args.kwargs["allow_redirects"])
        with mock.patch(GET, return_value=answer(302)), self.assertRaises(requests.RequestException):
            with self.gitlab.open_archive("acme/shop", "abc"):
                pass
        with mock.patch(GET, return_value=answer(body=[{"path": "a", "type": "blob", "id": "1"}])):
            self.assertEqual(self.gitlab.get_file_ids("acme/shop", "abc"), {"a": "1"})
