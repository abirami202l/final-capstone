"""Freelancer entity class."""

from datetime import datetime
from decimal import Decimal


class Freelancer:
    """Represents a freelancer registered on the marketplace."""

    def __init__(
        self,
        freelancer_id: int = 0,
        full_name: str = "",
        email: str = "",
        hourly_rate: Decimal = Decimal("0.00"),
        lifetime_earnings: Decimal = Decimal("0.00"),
        created_at: datetime | None = None,
    ) -> None:
        self._freelancer_id = freelancer_id
        self._full_name = full_name
        self._email = email
        self._hourly_rate = hourly_rate
        self._lifetime_earnings = lifetime_earnings
        self._created_at = created_at

    @property
    def freelancer_id(self) -> int:
        return self._freelancer_id

    @freelancer_id.setter
    def freelancer_id(self, value: int) -> None:
        self._freelancer_id = value

    @property
    def full_name(self) -> str:
        return self._full_name

    @full_name.setter
    def full_name(self, value: str) -> None:
        self._full_name = value

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        self._email = value

    @property
    def hourly_rate(self) -> Decimal:
        return self._hourly_rate

    @hourly_rate.setter
    def hourly_rate(self, value: Decimal) -> None:
        self._hourly_rate = value

    @property
    def lifetime_earnings(self) -> Decimal:
        return self._lifetime_earnings

    @lifetime_earnings.setter
    def lifetime_earnings(self, value: Decimal) -> None:
        self._lifetime_earnings = value

    @property
    def created_at(self) -> datetime | None:
        return self._created_at

    @created_at.setter
    def created_at(self, value: datetime | None) -> None:
        self._created_at = value

    def __repr__(self) -> str:
        return (
            f"Freelancer(freelancer_id={self._freelancer_id}, full_name={self._full_name!r}, "
            f"hourly_rate={self._hourly_rate}, lifetime_earnings={self._lifetime_earnings})"
        )
