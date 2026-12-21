"""Contract entity class."""

from datetime import datetime
from decimal import Decimal


class Contract:
    """Represents a contract created from an accepted proposal."""

    def __init__(
        self,
        contract_id: int = 0,
        proposal_id: int = 0,
        agreed_amount: Decimal = Decimal("0.00"),
        commission_rate: Decimal | None = None,
        commission_amount: Decimal | None = None,
        freelancer_payout: Decimal | None = None,
        status: str = "Offered",
        payment_status: str = "Unpaid",
        created_at: datetime | None = None,
        completed_at: datetime | None = None,
        paid_at: datetime | None = None,
    ) -> None:
        self._contract_id = contract_id
        self._proposal_id = proposal_id
        self._agreed_amount = agreed_amount
        self._commission_rate = commission_rate
        self._commission_amount = commission_amount
        self._freelancer_payout = freelancer_payout
        self._status = status
        self._payment_status = payment_status
        self._created_at = created_at
        self._completed_at = completed_at
        self._paid_at = paid_at

    @property
    def contract_id(self) -> int:
        return self._contract_id

    @contract_id.setter
    def contract_id(self, value: int) -> None:
        self._contract_id = value

    @property
    def proposal_id(self) -> int:
        return self._proposal_id

    @proposal_id.setter
    def proposal_id(self, value: int) -> None:
        self._proposal_id = value

    @property
    def agreed_amount(self) -> Decimal:
        return self._agreed_amount

    @agreed_amount.setter
    def agreed_amount(self, value: Decimal) -> None:
        self._agreed_amount = value

    @property
    def commission_rate(self) -> Decimal | None:
        return self._commission_rate

    @commission_rate.setter
    def commission_rate(self, value: Decimal | None) -> None:
        self._commission_rate = value

    @property
    def commission_amount(self) -> Decimal | None:
        return self._commission_amount

    @commission_amount.setter
    def commission_amount(self, value: Decimal | None) -> None:
        self._commission_amount = value

    @property
    def freelancer_payout(self) -> Decimal | None:
        return self._freelancer_payout

    @freelancer_payout.setter
    def freelancer_payout(self, value: Decimal | None) -> None:
        self._freelancer_payout = value

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        self._status = value

    @property
    def payment_status(self) -> str:
        return self._payment_status

    @payment_status.setter
    def payment_status(self, value: str) -> None:
        self._payment_status = value

    @property
    def created_at(self) -> datetime | None:
        return self._created_at

    @created_at.setter
    def created_at(self, value: datetime | None) -> None:
        self._created_at = value

    @property
    def completed_at(self) -> datetime | None:
        return self._completed_at

    @completed_at.setter
    def completed_at(self, value: datetime | None) -> None:
        self._completed_at = value

    @property
    def paid_at(self) -> datetime | None:
        return self._paid_at

    @paid_at.setter
    def paid_at(self, value: datetime | None) -> None:
        self._paid_at = value

    def __repr__(self) -> str:
        return (
            f"Contract(contract_id={self._contract_id}, proposal_id={self._proposal_id}, "
            f"agreed_amount={self._agreed_amount}, status={self._status!r}, "
            f"payment_status={self._payment_status!r})"
        )
