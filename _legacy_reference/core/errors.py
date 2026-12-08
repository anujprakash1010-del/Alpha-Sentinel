"""Application-level exceptions."""
class SIPError(Exception):
    """Base exception for expected application errors."""


class ValidationError(SIPError):
    """Raised for invalid user input."""
