"""A commit of a GitHub or GitLab repository, downloaded once for a job whose
standards would otherwise each read the same files through the platform's
limited API.

The platform's archive is not always the commit: ``.gitattributes`` can leave
files out of it or rewrite them. So the commit's own list of files is the
truth, and a file from the archive is kept only when its content has the id
that list gives it. Whatever is not kept (also links and large files) is read
through the API, as without a download.
"""
from app.infrastructure.commit_files.commit_download import CommitDownload
from app.infrastructure.commit_files.downloaded_commit import DownloadedCommit
from app.infrastructure.commit_files.downloaded_source import DownloadedSource

__all__ = ["CommitDownload", "DownloadedCommit", "DownloadedSource"]
