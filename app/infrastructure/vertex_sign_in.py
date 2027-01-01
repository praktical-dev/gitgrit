"""Signing in to Google Vertex AI with a workspace's service account."""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time

import jwt
import requests

from sandbox_image.llm_client import ProviderError

_PROVIDER = "vertex_ai"
# Google's own address, not the key file's ``token_uri``: that is user input,
# and the signed request must not go anywhere else.
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_SCOPE = "https://www.googleapis.com/auth/cloud-platform"
_LIFETIME = 3600  # the longest Google allows
_RENEW_BEFORE = 600  # longer than any run
_REGIONAL_HOST = re.compile(r"^https://([a-z0-9-]+)-aiplatform\.googleapis\.com$")
_GLOBAL_HOST = "https://aiplatform.googleapis.com"


class VertexSignIn:
    """Turns a service account's JSON key into what the LLM client needs: a
    one-hour access token and the project's address.

    It runs on the host, so the sandbox, which runs the workspace's own code,
    gets the token and never the account's private key.
    """

    _tokens: dict[str, tuple[str, float]] = {}
    _lock = threading.Lock()

    def __init__(self, key: str, base_url: str = ""):
        """``base_url`` picks the location: empty is global, else
        ``https://<region>-aiplatform.googleapis.com``. Raises ``ValueError``
        on anything that is not a service account key or a Vertex address."""
        try:
            account = json.loads(key)
            self._email = account["client_email"]
            self._private_key = account["private_key"]
            self._project = account["project_id"]
        except (ValueError, KeyError, TypeError):
            raise ValueError(
                "Vertex AI signs in with a service account: paste the whole JSON key file as the API key."
            ) from None
        self._host = (base_url or "").strip().rstrip("/") or _GLOBAL_HOST
        region = _REGIONAL_HOST.match(self._host)
        if region is None and self._host != _GLOBAL_HOST:
            raise ValueError("The base URL for Vertex AI is https://<region>-aiplatform.googleapis.com, or empty.")
        self._location = region.group(1) if region else "global"
        self._cache_key = hashlib.sha256(key.encode()).hexdigest()

    @classmethod
    def prepare(cls, role: dict) -> dict:
        """A resolved LLM role ready to call: a Vertex AI role is signed in,
        any other comes back as it is."""
        if not role.get("model", "").startswith(f"{_PROVIDER}/"):
            return role
        sign_in = cls(role.get("api_key") or "", role.get("base_url") or "")
        return {**role, "api_key": sign_in.access_token(), "base_url": sign_in.address}

    @property
    def address(self) -> str:
        return f"{self._host}/v1/projects/{self._project}/locations/{self._location}"

    def access_token(self) -> str:
        with self._lock:
            token, expires = self._tokens.get(self._cache_key, ("", 0.0))
            if time.time() < expires - _RENEW_BEFORE:
                return token
            token, expires = self._request_token()
            self._tokens[self._cache_key] = (token, expires)
            return token

    def _request_token(self) -> tuple[str, float]:
        now = int(time.time())
        claims = {"iss": self._email, "scope": _SCOPE, "aud": _TOKEN_URL, "iat": now, "exp": now + _LIFETIME}
        try:
            assertion = jwt.encode(claims, self._private_key, algorithm="RS256")
        except (ValueError, TypeError, jwt.PyJWTError):
            raise ProviderError(_PROVIDER, reason="the service account's private key is not valid") from None
        try:
            response = requests.post(
                _TOKEN_URL,
                data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
                timeout=10,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise ProviderError(_PROVIDER, reason=f"could not sign in: {type(exc).__name__}") from None
        if response.status_code != 200:
            raise ProviderError.from_response(_PROVIDER, response.status_code, response.text, secret=assertion)
        data = response.json()
        return data["access_token"], now + float(data.get("expires_in") or _LIFETIME)
