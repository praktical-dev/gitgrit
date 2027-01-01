class IncompleteTree(Exception):
    """The platform listed only part of a repository's files, so a file
    missing from the list may still be in the repository."""
