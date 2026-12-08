class SIPError(Exception):
    """Base application error."""

class ValidationError(SIPError):
    """Expected validation failure."""
