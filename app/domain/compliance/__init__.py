"""Compliance reports: how a project holds the standards attached to it, at
a point in time, with the evidence behind each. Pure, no I/O, no ORM.

Shaped like an audit workpaper: the scope (project, revision, when), a
summary, one row per attached standard (a control), the exceptions, and an
evidence appendix.

Rules:
1. Every attached standard has a row, including those with no result yet:
   an auditor needs the whole population, not only what ran.
2. A row's conclusion (``Conclusion``) weighs its result and its evidence
   together: a standard *holds* only when it passed and GitGrit verified
   every piece of its evidence. A pass resting on no evidence, or on some
   that could not be read back, holds *unverified*; any evidence the files
   contradict makes the row *contested*, whatever the result said, since
   the result cannot be trusted until someone looks.
3. Exceptions are the rows that do not hold: failed, contested, errored,
   not run. Required standards come first. A standard for languages the
   project does not use *does not apply*: it is listed, but it is neither
   an exception nor counted among the applicable ones.
4. A report carries a fingerprint: the SHA-256 of its content in canonical
   JSON (``ReportFingerprint``), so a copy handed to an auditor can be
   checked against the one GitGrit produced.
5. The reader chooses what a report lists (``ReportSelection``: everything,
   or what needs attention) and whether it carries the evidence. The report
   says what was chosen, and its summary always covers every standard, so a
   shorter report never passes for the whole picture.

Vocabulary, one class per term: ``Conclusion``, ``ControlResult``,
``ComplianceReport``, ``ReportFingerprint``, ``ReportSelection``.
"""
from app.domain.compliance.compliance_report import ComplianceReport
from app.domain.compliance.conclusion import Conclusion
from app.domain.compliance.control_result import ControlResult
from app.domain.compliance.report_fingerprint import ReportFingerprint
from app.domain.compliance.report_selection import ReportSelection
