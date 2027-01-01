"""Where the evidence verifier reads files from (``app.domain.evidence.Source``):
an artifact commit's extracted files, or a Git platform at a commit."""
from app.infrastructure.evidence.directory_source import DirectorySource
from app.infrastructure.evidence.platform_source import PlatformSource
