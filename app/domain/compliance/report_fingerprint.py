from __future__ import annotations

import hashlib
import json


class ReportFingerprint:
    """The SHA-256 of a report's content in canonical JSON (rule 4): keys
    sorted, no spaces, UTF-8. The same content always gives the same
    fingerprint; any change to it gives another."""

    @staticmethod
    def canonical(payload: dict) -> bytes:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()

    @classmethod
    def signed(cls, content: dict) -> dict:
        """``content`` with its fingerprint beside it: the file people
        download."""
        return {**content, "fingerprint": {"algorithm": "sha256", "value": cls.of(content)}}

    @classmethod
    def of(cls, payload: dict) -> str:
        return hashlib.sha256(cls.canonical(payload)).hexdigest()
