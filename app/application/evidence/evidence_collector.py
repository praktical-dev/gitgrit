from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from app.application.evidence.file_listings import FileListings
from app.domain.evidence import (
    LIMITS,
    EvidenceItem,
    EvidenceVerifier,
    InvalidEvidence,
    PathScope,
    Source,
    VerificationState,
)
from app.domain.models import Evidence, StandardExecution

logger = logging.getLogger(__name__)

# How many refused items a run keeps the reasons of.
MAX_REJECTIONS = 10


class EvidenceCollector:
    """Takes the evidence a run sent back, checks each item against the
    files with GitGrit's own verifier (rule 3) and stores it on the run.

    The sandbox's word is never stored as verified: an item the verifier
    cannot check stays unverifiable, and one the files contradict is a
    mismatch, with what the location really says beside it."""

    def record(
        self,
        execution: StandardExecution,
        raw_items,
        examined,
        sources: dict[PathScope, Source],
        revision: str,
    ) -> list[Evidence]:
        items, rejected = self._parse(raw_items)
        verifier = EvidenceVerifier(sources)
        now = timezone.now()
        rows, listings = [], {}
        for ordinal, item in enumerate(items):
            try:
                finding = verifier.verify(item)
            except Exception as exc:  # a broken source never fails the run
                logger.exception("Verifying evidence of execution %s", execution.pk)
                finding = None
                note = f"Could not be checked: {exc}"
            files = finding.file_list if finding else None
            if files and files.sha256 not in listings:
                listings[files.sha256] = FileListings.keep(execution.project.tenant_id, files)
            rows.append(
                Evidence(
                    execution=execution,
                    ordinal=ordinal,
                    kind=item.kind.value,
                    supports=item.supports.value,
                    scope=item.scope.value,
                    path=item.path,
                    claim=item.claim,
                    quote=item.quote,
                    start_line=item.start_line,
                    end_line=item.end_line,
                    start_column=item.start_column,
                    end_column=item.end_column,
                    revision=revision,
                    state=(finding.state if finding else VerificationState.UNVERIFIABLE).value,
                    note=finding.note if finding else note,
                    observed=finding.observed if finding else "",
                    observed_start_line=finding.observed_start_line if finding else None,
                    observed_end_line=finding.observed_end_line if finding else None,
                    observed_start_column=finding.observed_start_column if finding else None,
                    observed_end_column=finding.observed_end_column if finding else None,
                    context=finding.context if finding else "",
                    context_start_line=finding.context_start_line if finding else None,
                    content_sha256=finding.content_sha256 if finding else "",
                    listing=listings[files.sha256] if files else None,
                    verified_at=now,
                )
            )
        with transaction.atomic():
            execution.evidence.all().delete()
            Evidence.objects.bulk_create(rows)
            execution.examined = self._examined(examined, rejected)
            execution.save(update_fields=["examined"])
        return rows

    @staticmethod
    def _parse(raw_items) -> tuple[list[EvidenceItem], list[str]]:
        items, rejected = [], []
        for raw in raw_items if isinstance(raw_items, list) else []:
            if len(items) >= LIMITS.max_items:
                rejected.append(f"Over {LIMITS.max_items} items: the rest were dropped.")
                break
            try:
                items.append(EvidenceItem.from_dict(raw))
            except InvalidEvidence as exc:
                rejected.append(str(exc))
        return items, rejected

    @staticmethod
    def _examined(examined, rejected: list[str]) -> dict:
        examined = examined if isinstance(examined, dict) else {}
        listed = examined.get("listed") if isinstance(examined.get("listed"), dict) else {}
        read = examined.get("read") if isinstance(examined.get("read"), list) else []
        result = {
            "listed": {k: int(v) for k, v in listed.items() if k in ("project", "repository") and isinstance(v, int)},
            "read": [str(p)[: LIMITS.max_path_chars] for p in read[:500]],
        }
        if rejected:
            result["rejected"] = rejected[:MAX_REJECTIONS]
            result["rejected_count"] = len(rejected)
        return result
