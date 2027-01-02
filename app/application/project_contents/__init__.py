"""What a project holds, its languages and its technologies, read again as it
changes, and its checks held to that: a standard never runs on a project it is
not for (``app.domain.standards``, rule 4).

A check is queued from what the project was last seen to hold. Its background
job then looks again (``ContentsScan``, ``CheckContents``): a webhook cannot
wait for that. When nothing could be queued only because no standard was for
the project, ``ContentsLookout`` does the looking instead.

Where each comes from:

- **Technologies**: the files at the commit (``app.domain.technologies``).
- **Languages** of a whole repository: the platform's own list. It covers the
  default branch only, and the platform may bring it up to date a while after
  the push. An empty list never erases a known one: it is what a platform says
  while it is still counting.
- **Languages** of a project inside a monorepo: counted from its files at the
  commit (``app.domain.projects.languages``).
- **Languages** of an artifact project: counted when a version is uploaded.
"""
from app.application.project_contents.check_contents import CheckContents
from app.application.project_contents.contents_lookout import ContentsLookout
from app.application.project_contents.contents_scan import ContentsScan

__all__ = ["CheckContents", "ContentsLookout", "ContentsScan"]
