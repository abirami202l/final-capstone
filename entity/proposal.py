"""Proposal entity class."""

from datetime import datetime
from decimal import Decimal


class Proposal:
    """Represents a freelancer's proposal for a job."""

    def __init__(
        self,
        proposal_id: int = 0,
        job_id: int = 0,
        freelancer_id: int = 0,
        bid_amount: Decimal = Decimal("0.00"),
        cover_letter: str = "",
        skill_match_score: Decimal = Decimal("0.00"),
        status: str = "Pending",
        submitted_at: datetime | None = None,
    ) -> None:
        self._proposal_id = proposal_id
        self._job_id = job_id
        self._freelancer_id = freelancer_id
        self._bid_amount = bid_amount
        self._cover_letter = cover_letter
        self._skill_match_score = skill_match_score
        self._status = status
        self._submitted_at = submitted_at

    @property
    def proposal_id(self) -> int:
        return self._proposal_id

    @proposal_id.setter
    def proposal_id(self, value: int) -> None:
        self._proposal_id = value

    @property
    def job_id(self) -> int:
        return self._job_id

    @job_id.setter
    def job_id(self, value: int) -> None:
        self._job_id = value

    @property
    def freelancer_id(self) -> int:
        return self._freelancer_id

    @freelancer_id.setter
    def freelancer_id(self, value: int) -> None:
        self._freelancer_id = value

    @property
    def bid_amount(self) -> Decimal:
        return self._bid_amount

    @bid_amount.setter
    def bid_amount(self, value: Decimal) -> None:
        self._bid_amount = value

    @property
    def cover_letter(self) -> str:
        return self._cover_letter

    @cover_letter.setter
    def cover_letter(self, value: str) -> None:
        self._cover_letter = value

    @property
    def skill_match_score(self) -> Decimal:
        return self._skill_match_score

    @skill_match_score.setter
    def skill_match_score(self, value: Decimal) -> None:
        self._skill_match_score = value

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        self._status = value

    @property
    def submitted_at(self) -> datetime | None:
        return self._submitted_at

    @submitted_at.setter
    def submitted_at(self, value: datetime | None) -> None:
        self._submitted_at = value

    def __repr__(self) -> str:
        return (
            f"Proposal(proposal_id={self._proposal_id}, job_id={self._job_id}, "
            f"freelancer_id={self._freelancer_id}, bid_amount={self._bid_amount}, "
            f"skill_match_score={self._skill_match_score}, status={self._status!r})"
        )
