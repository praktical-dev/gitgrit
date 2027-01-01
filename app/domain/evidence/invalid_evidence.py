class InvalidEvidence(ValueError):
    """An evidence item that cannot be read: an unknown kind, a missing path,
    a quote without text. The message says which."""
