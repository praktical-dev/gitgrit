class SourceUnreadable(Exception):
    """A source could not answer about a file that exists (binary, too
    large, the platform is down): the item is unverifiable, not false
    (rule 3)."""
