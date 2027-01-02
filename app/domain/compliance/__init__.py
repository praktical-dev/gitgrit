"""Compliance reports: how a project holds the standards attached to it, or
how chosen projects hold chosen standards, at a point in time, with the
evidence behind each. Pure, no I/O, no ORM.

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

A workspace report (``WorkspaceReport``), such as "SOC 2":
6. It covers every chosen standard on every chosen project. A standard is
   chosen by hand or by a label, a project by hand, by a stack or as part of
   the whole workspace; labels, stacks and the workspace stay live, so what
   joins them joins the report.
7. A chosen standard that is not attached to a chosen project is *not
   checked*, and counts as a gap: leaving it out would make the report look
   better than the projects are. A standard is met when it holds on every
   project it is for.
8. It reads results as of a moment (``ReportMoment``): now, or the end of a
   past day, from the newest result saved by then. The choice of standards
   and projects is today's; projects added after that day are left out.
9. A saved copy keeps the report's whole content and never changes, whatever
   later happens to the projects, the standards or the report.

Vocabulary, one class per term: ``Conclusion``, ``ControlResult``,
``ComplianceReport``, ``ReportFingerprint``, ``ReportSelection``, ``ReportCell``, ``ReportMoment``,
``WorkspaceReport``.
"""
from app.domain.compliance.compliance_report import ComplianceReport
from app.domain.compliance.conclusion import Conclusion
from app.domain.compliance.control_result import ControlResult
from app.domain.compliance.report_cell import ReportCell
from app.domain.compliance.report_fingerprint import ReportFingerprint
from app.domain.compliance.report_selection import ReportSelection
from app.domain.compliance.report_moment import ReportMoment
from app.domain.compliance.workspace_report import WorkspaceReport
