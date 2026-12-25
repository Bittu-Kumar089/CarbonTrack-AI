"""Domain errors.

Services raise these instead of HTTPException so they stay usable outside the
web layer (seeding, scripts, tests). main.py turns them into JSON responses
using the status code declared on each class.
"""


class DomainError(Exception):
    status_code = 400


class NotFoundError(DomainError):
    status_code = 404


class FactorNotFoundError(DomainError):
    """No emission factor version covers the date of the activity."""

    status_code = 422


class UnitMismatchError(DomainError):
    status_code = 422


class ScopeMismatchError(DomainError):
    status_code = 422


class FactorOverlapError(DomainError):
    """A new factor version would overlap an existing validity window."""

    status_code = 409


class NothingToChangeError(DomainError):
    status_code = 400


class MetricNotFoundError(DomainError):
    status_code = 404
