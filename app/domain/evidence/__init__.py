"""Evidence: why a standard passed or failed, pinned to exact locations, and
checked against the code by GitGrit itself. Pure, no I/O, no ORM.

Compliance tools back every control with evidence an auditor can trace to
its source; GitGrit backs every standard result the same way. Modelled on
SARIF results (a location is a path plus a line region plus the snippet
there) and OSCAL observations (evidence is collected at a time, from a
subject, by a method, and either supports the finding or it does not).

Rules:
1. An evidence item makes one checkable claim about the files the run read
   (``EvidenceKind``): these lines say this text (a quote), this file exists,
   or no file matches this path. Each item supports the result passing or
   failing (``Supports``), and says so in plain words (``claim``). A quote
   may pin its exact span with two cursors, start and end, each a line and
   a column (``TextSpan``); a verified quote always ends up with one.
2. A path is project-relative, or repository-relative for a project inside
   a monorepo that looks outside its own directory (``PathScope``).
3. A standard's own word is not evidence: whoever wrote the item (the
   standard's code, or a model the standard asked) may be wrong. Once the
   run ends, GitGrit re-reads every location itself, at the commit the run
   read, outside the sandbox the standard ran in (``EvidenceVerifier``):
   - a quote is verified only when the quoted text is at the lines it names
     (line endings and trailing spaces aside), and, when it names columns,
     is exactly the text between its two cursors; found elsewhere in the
     file, or not at all, it is a mismatch, and the verifier records what
     the location really says;
   - the verifier keeps the lines around each quote as its proof, so a
     reader sees the span in place even if the repository later changes;
   - a present file must exist, an absent one must match no file;
   - what cannot be read (a binary or oversized file, a platform outage) is
     unverifiable, never verified.
4. A result's evidence stands (``EvidenceStanding``) as verified when every
   item is, contested when any item is a mismatch, partial when some could
   not be checked, and unsupported when there is none.
5. Evidence is capped (``LIMITS``): a run keeps at most so many items, and a
   quote or claim so many characters, so a runaway standard cannot flood
   the database.
6. That no file matches is only checkable with the files at hand, so an
   absent check keeps the list it looked through (``FileList``): every path,
   up to a cap, with the full count and a hash of them all.

Vocabulary, one class per term: ``EvidenceKind``, ``Supports``,
``PathScope``, ``EvidenceItem``, ``InvalidEvidence``, ``EvidenceLimits``,
``Source``, ``SourceUnreadable``, ``RootedSource``, ``QuoteText``, ``TextSpan``, ``VerificationState``, ``Verification``,
``EvidenceVerifier``, ``EvidenceStanding``, ``EvidenceSummary``, ``FileList``.
"""
from app.domain.evidence.evidence_item import EvidenceItem
from app.domain.evidence.evidence_kind import EvidenceKind
from app.domain.evidence.evidence_limits import LIMITS, EvidenceLimits
from app.domain.evidence.evidence_standing import EvidenceStanding
from app.domain.evidence.evidence_summary import EvidenceSummary
from app.domain.evidence.evidence_verifier import EvidenceVerifier
from app.domain.evidence.file_list import FileList
from app.domain.evidence.invalid_evidence import InvalidEvidence
from app.domain.evidence.path_scope import PathScope
from app.domain.evidence.quote_text import QuoteText
from app.domain.evidence.rooted_source import RootedSource
from app.domain.evidence.source import Source
from app.domain.evidence.source_unreadable import SourceUnreadable
from app.domain.evidence.supports import Supports
from app.domain.evidence.text_span import TextSpan
from app.domain.evidence.verification import Verification
from app.domain.evidence.verification_state import VerificationState
