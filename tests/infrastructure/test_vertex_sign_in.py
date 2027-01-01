import json
from unittest.mock import Mock, patch

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.test import SimpleTestCase

from app.infrastructure.sandbox.runner import SandboxRunner
from app.infrastructure.vertex_sign_in import VertexSignIn
from sandbox_image.llm_client import ProviderError

POST = "app.infrastructure.vertex_sign_in.requests.post"


class VertexSignInTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pem = cls.private.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        ).decode()
        cls.key = json.dumps({
            "client_email": "bot@acme.example", "private_key": pem, "project_id": "acme",
            "token_uri": "https://evil.example/token",
        })

    def setUp(self):
        VertexSignIn._tokens.clear()

    def google(self, status=200, text="", **answer):
        return patch(POST, return_value=Mock(status_code=status, text=text, json=lambda: answer))

    def test_it_trades_the_key_for_a_token_and_keeps_it(self):
        with self.google(access_token="token", expires_in=3600) as post:
            self.assertEqual(VertexSignIn(self.key).access_token(), "token")
            self.assertEqual(VertexSignIn(self.key).access_token(), "token")
        post.assert_called_once()
        # Google's address, whatever the key file says.
        self.assertEqual(post.call_args.args, ("https://oauth2.googleapis.com/token",))
        claims = jwt.decode(
            post.call_args.kwargs["data"]["assertion"], self.private.public_key(), algorithms=["RS256"],
            audience="https://oauth2.googleapis.com/token",
        )
        self.assertEqual(claims["iss"], "bot@acme.example")

    def test_a_token_about_to_end_is_renewed(self):
        with self.google(access_token="token", expires_in=300) as post:
            VertexSignIn(self.key).access_token()
            VertexSignIn(self.key).access_token()
        self.assertEqual(post.call_count, 2)

    def test_the_address_follows_the_region(self):
        self.assertEqual(
            VertexSignIn(self.key).address, "https://aiplatform.googleapis.com/v1/projects/acme/locations/global"
        )
        self.assertEqual(
            VertexSignIn(self.key, "https://europe-west4-aiplatform.googleapis.com/").address,
            "https://europe-west4-aiplatform.googleapis.com/v1/projects/acme/locations/europe-west4",
        )

    def test_what_is_not_a_service_account_or_vertex_is_refused(self):
        for key in ("AIza-plain-key", "[]", "{}"):
            with self.subTest(key), self.assertRaisesRegex(ValueError, "service account"):
                VertexSignIn(key)
        with self.assertRaisesRegex(ValueError, "base URL for Vertex AI"):
            VertexSignIn(self.key, "https://evil.example")

    def test_a_refused_sign_in_keeps_the_status(self):
        with self.google(400, '{"error": "invalid_grant", "error_description": "gone"}'):
            with self.assertRaises(ProviderError) as caught:
                VertexSignIn(self.key).access_token()
        self.assertEqual(caught.exception.status_code, 400)
        self.assertIn("invalid_grant", str(caught.exception))

    def test_the_sandbox_gets_the_token_and_never_the_key(self):
        other = {"model": "openai/x", "api_key": "k", "base_url": ""}
        given = {"ref": "main", "llm_roles": {
            "reasoning": {"model": "vertex_ai/gemini-x", "api_key": self.key, "base_url": "", "provider_id": "1"},
            "code": other,
        }}
        with self.google(access_token="token", expires_in=3600):
            sent = SandboxRunner._signed_in(given)
        self.assertNotIn("PRIVATE KEY", json.dumps(sent))
        self.assertEqual(sent["llm_roles"]["reasoning"]["api_key"], "token")
        self.assertIn("/projects/acme/", sent["llm_roles"]["reasoning"]["base_url"])
        self.assertEqual(sent["llm_roles"]["reasoning"]["provider_id"], "1")
        self.assertEqual(sent["llm_roles"]["code"], other)
        self.assertIn("PRIVATE KEY", json.dumps(given))  # the caller's copy is untouched
        self.assertEqual(SandboxRunner._signed_in({"ref": "main"}), {"ref": "main"})
