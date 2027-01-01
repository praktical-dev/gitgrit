"""The files evidence is checked against, when a job's runs go at once."""
import threading
from unittest import mock

from django.test import SimpleTestCase

from app.application.evidence.evidence_sources import EvidenceSources


class EvidenceSourcesThreadTests(SimpleTestCase):
    def test_each_thread_makes_its_own_client_once(self):
        sources = EvidenceSources()
        project = mock.Mock(platform_connection_id="c1")
        seen = {}

        def read(name):
            seen[name] = [sources._client(project), sources._client(project)]

        with mock.patch(
            "app.application.evidence.evidence_sources.get_platform_client", side_effect=lambda _: object()
        ):
            threads = [threading.Thread(target=read, args=(n,)) for n in ("a", "b")]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

        self.assertIs(seen["a"][0], seen["a"][1])
        self.assertIsNot(seen["a"][0], seen["b"][0])
