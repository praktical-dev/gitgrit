"""Best-effort discovery of the models an LLM provider supports.

Runs host-side (never in the sandbox), through the same client the agents use
(``sandbox_image/llm_client``). Returns a list of bare model-name strings; an
empty list means discovery isn't supported or failed, and the UI falls back to
manual entry.

Two steps: fetch the provider's catalog, then keep only the models *this key*
can call. Most list endpoints don't reflect entitlements — a free-tier Gemini
key lists every Gemini model, an Anthropic key with no credit lists every
Claude — so each candidate gets one tiny completion (the exact call the agent
makes). A model is dropped only on a definite rejection (400/401/402/403/404, or
a 429 that means no quota at all); timeouts, 5xx and other unknowns keep the
model so a flaky network never hides one.
"""
from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

from app.domain.models import LLMProviderType
from app.infrastructure.vertex_sign_in import VertexSignIn
from sandbox_image.llm_client import PROVIDERS, LLMClient, ModelCatalog, ProviderError

logger = logging.getLogger(__name__)

# HTTP statuses that mean "this key can't use this model": bad model, bad key,
# no credit (Gemini 402 "prepayment credits are depleted", Anthropic 400
# "credit balance is too low"), no permission, retired model (Gemini 404
# "no longer available to new users").
_REJECT_STATUSES = frozenset({400, 401, 402, 403, 404})

# A model that thinks first can run out of the probe's one token, which OpenAI
# answers with a 400: the key may use the model all the same.
_RAN_OUT_OF_TOKENS = "model output limit was reached"

PROBE_TIMEOUT = 8.0  # seconds per model
PROBE_BUDGET = 20.0  # seconds for the whole batch; Kamal proxy cuts at 30s
PROBE_WORKERS = 8


def fetch_catalog(
    provider_type: str, base_url: str, api_key: str, timeout: float = 10.0
) -> list[str]:
    """The provider's full model list, unfiltered. Raises on failure."""
    return ModelCatalog(provider_type, api_key=api_key, base_url=base_url).names(timeout=timeout)


@dataclass(frozen=True)
class ProbeResult:
    """Outcome of one access probe. ``verdict``: True usable, False rejected,
    None unknown (kept). ``detail`` is the provider's error text, whitespace
    collapsed and truncated, for logs and the ``probe_llm_models`` command."""

    model: str
    verdict: bool | None
    status: int | None = None
    detail: str = ""

    @property
    def label(self) -> str:
        return {True: "usable", False: "rejected", None: "unknown"}[self.verdict]


def _probe_model(
    provider_type: str, base_url: str, api_key: str, model: str, timeout: float
) -> ProbeResult:
    try:
        LLMClient(f"{provider_type}/{model}", api_key=api_key, base_url=base_url).complete(
            [{"role": "user", "content": "hi"}], max_tokens=1, timeout=timeout, retries=0
        )
        return ProbeResult(model, True, 200)
    except ProviderError as exc:
        return ProbeResult(model, _verdict(exc), exc.status_code, exc.reason[:400])
    except Exception as exc:  # noqa: BLE001 — a probe never raises
        return ProbeResult(model, None, None, f"{type(exc).__name__}: {exc}"[:400])


def _verdict(exc: ProviderError) -> bool | None:
    if exc.status_code == 429:
        return not exc.is_out_of_quota
    if exc.status_code in _REJECT_STATUSES:
        return _RAN_OUT_OF_TOKENS in exc.body
    return None


def probe_models(
    provider_type: str,
    base_url: str,
    api_key: str,
    models: list[str],
    *,
    timeout: float = PROBE_TIMEOUT,
    budget: float = PROBE_BUDGET,
) -> list[ProbeResult]:
    """Probe every model in parallel; results in catalog order.

    Runs under a wall-clock ``budget``. Anything still unanswered at the
    deadline comes back as unknown (kept), never rejected.
    """
    if not models:
        return []
    results: dict[str, ProbeResult] = {}
    pool = ThreadPoolExecutor(max_workers=PROBE_WORKERS)
    futures = {
        pool.submit(_probe_model, provider_type, base_url, api_key, m, timeout): m
        for m in models
    }
    started = time.monotonic()
    try:
        for fut in as_completed(futures, timeout=budget):
            results[futures[fut]] = fut.result()
    except TimeoutError:
        logger.warning(
            "LLM model probe for %s hit the %.0fs budget; keeping %d unprobed",
            provider_type, budget, len(models) - len(results),
        )
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    ordered = [
        results.get(m, ProbeResult(m, None, None, f"no answer within {budget:.0f}s budget"))
        for m in models
    ]
    for r in ordered:
        logger.info(
            "LLM model probe %s/%s: %s (%s) %s",
            provider_type, r.model, r.label, r.status, r.detail[:200],
        )
    logger.info(
        "LLM model probe for %s: %d/%d usable in %.1fs",
        provider_type, sum(1 for r in ordered if r.verdict is not False), len(models),
        time.monotonic() - started,
    )
    return ordered


def _usable_models(
    provider_type: str,
    base_url: str,
    api_key: str,
    models: list[str],
    *,
    timeout: float = PROBE_TIMEOUT,
    budget: float = PROBE_BUDGET,
) -> list[str]:
    """Filter ``models`` to those the key can call; keeps catalog order."""
    results = probe_models(provider_type, base_url, api_key, models, timeout=timeout, budget=budget)
    return [r.model for r in results if r.verdict is not False]


@dataclass(frozen=True)
class Discovery:
    """What discovery found: the usable models plus, when nothing is usable,
    the provider's own explanation (e.g. "Your prepayment credits are
    depleted") so the UI can say *why* instead of just "none"."""

    models: list[str]
    results: list[ProbeResult]

    @property
    def reason(self) -> str:
        if self.models or not self.results:
            return ""
        rejected = [r for r in self.results if r.verdict is False]
        if not rejected:
            return ""
        # The most common rejection text is the story for this key.
        counts: dict[str, int] = {}
        for r in rejected:
            counts[r.detail] = counts.get(r.detail, 0) + 1
        text = max(counts, key=counts.get)
        text = text.split(". ")[0].rstrip(".")  # first sentence is enough
        return text[:140]


def discover(
    provider_type: str, base_url: str, api_key: str, timeout: float = 10.0
) -> Discovery:
    """Catalog → probe → the models this key can use. Empty on any failure."""
    try:
        catalog = fetch_catalog(provider_type, base_url, api_key, timeout)
    except Exception as exc:  # noqa: BLE001 — best-effort; caller falls back
        logger.warning("LLM model discovery failed for %s: %s", provider_type, exc)
        return Discovery([], [])
    if PROVIDERS[provider_type].listed_means_usable:
        return Discovery(catalog, [])
    results = probe_models(provider_type, base_url, api_key, catalog)
    return Discovery([r.model for r in results if r.verdict is not False], results)


def discover_models(
    provider_type: str, base_url: str, api_key: str, timeout: float = 10.0
) -> list[str]:
    """Return the model IDs this key can use, or [] on failure (manual fallback)."""
    return discover(provider_type, base_url, api_key, timeout).models


def test_provider(
    provider_type: str, base_url: str, api_key: str, timeout: float = 10.0
) -> bool:
    """True when the provider accepts the credentials: its models endpoint,
    or for Vertex AI the sign-in."""
    try:
        if provider_type == LLMProviderType.VERTEX_AI:
            VertexSignIn(api_key, base_url).access_token()
            return True
        fetch_catalog(provider_type, base_url, api_key, timeout)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.info("LLM provider test failed for %s: %s", provider_type, exc)
        return False
