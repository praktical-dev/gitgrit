from __future__ import annotations

from dataclasses import dataclass

from app.domain.scoring.check_run import CheckRun
from app.domain.scoring.commit_score_outcome import CommitScoreOutcome


@dataclass(frozen=True)
class CommitCheckRequest:
    """A request for one commit to be checked, when it may have a check
    already: CI's ``gitgrit check`` after the push or pull request GitGrit
    heard about, or that push or pull request's webhook after CI asked.

    The commit's newest check on the branch answers it, so nothing runs
    twice, when:

    1. it is still going, or it ended in a verdict (failed or scored). A
       check that ended with no score (a standard errored or never ran)
       does not: asking again is how a run that broke is retried;
    2. and it expects every standard in ``needed`` (standard ids), when the
       request names them: what a webhook would run on the commit. CI names
       none: the check GitGrit started for the commit's own push or pull
       request is the check of record, whatever its event matched.

    With no check of the commit, or none that answers, a new check runs."""

    needed: tuple[str, ...] = ()

    def answered_by(self, newest: CheckRun | None) -> bool:
        if newest is None or not newest.expected:
            return False
        if not {str(i) for i in self.needed} <= {str(i) for i in newest.expected.standard_ids}:
            return False
        return newest.outcome in (
            CommitScoreOutcome.CHECKING,
            CommitScoreOutcome.FAILED,
            CommitScoreOutcome.SCORED,
        )
