"""Failures that stop a run.

A failed run must never be mistaken for a day with no tenders, so every failure raises.
"""


class SourceError(Exception):
    """A source could not be read."""


class FetchError(SourceError):
    """A request failed or returned an unusable response."""


class AccessRefusedError(SourceError):
    """A site's rules, opt-out signals or blocking say we must not fetch."""


class FeedError(SourceError):
    """The feed arrived but cannot be trusted as a list of tenders."""


class ProfileError(Exception):
    """The product profile cannot be used. Screening with a wrong profile would hide tenders."""
