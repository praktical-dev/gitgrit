"""Which technologies a project uses, read from its files, so a standard runs
only where there is something for it to check. No AI, no guessing.

Rules:

1. A standard may name technologies (its criteria's ``technologies``). It is
   for the projects that use any of them; naming none, it is for every project
   (``standards.TechnologyFilter``).
2. A technology is in use when a file of the project shows it
   (``TechnologyDetector``). Files only tests read, and vendored or generated
   ones, don't count. Pipelines are the whole repository's: a monorepo keeps
   them at its root.
3. Unknown is not "none": until a project's files were looked at, or when they
   can't be listed, every standard may be for it.
4. A branch is read for itself: a pull request that adds Kubernetes is checked
   by the Kubernetes standards. What the project uses is what its default
   branch's newest commit shows.
"""
from app.domain.technologies.detected_technologies import DetectedTechnologies
from app.domain.technologies.technology import Technology
from app.domain.technologies.technology_detector import TechnologyDetector

__all__ = ["DetectedTechnologies", "Technology", "TechnologyDetector"]
