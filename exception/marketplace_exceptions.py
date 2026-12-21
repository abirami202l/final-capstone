"""User-defined exceptions for the Gig Workforce and Freelance Talent Marketplace."""


class MarketplaceException(Exception):
    """Base exception for all marketplace domain and infrastructure errors."""


class RecordNotFoundException(MarketplaceException):
    """Raised when a requested database record does not exist."""


class DuplicateProposalException(MarketplaceException):
    """Raised when a freelancer submits more than one proposal for the same job (BR2)."""


class ProposalAcceptanceException(MarketplaceException):
    """Raised when accepting a proposal violates BR1 or job/proposal state rules."""


class ReviewNotAllowedException(MarketplaceException):
    """Raised when a review is attempted before contract completion or more than once (BR3)."""


class InvalidContractStateException(MarketplaceException):
    """Raised when a contract lifecycle transition or payment operation is invalid (BR4)."""


class InvalidInputException(MarketplaceException):
    """Raised when user or caller input fails validation rules."""


class DatabaseConnectionException(MarketplaceException):
    """Raised when SQL Server or MongoDB connection/configuration fails."""
