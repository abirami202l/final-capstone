"""Review entity class."""

from datetime import datetime


class Review:
    """Represents a client review for a completed contract."""

    def __init__(
        self,
        review_id: int = 0,
        contract_id: int = 0,
        rating: int = 5,
        comment: str = "",
        reviewed_at: datetime | None = None,
    ) -> None:
        self._review_id = review_id
        self._contract_id = contract_id
        self._rating = rating
        self._comment = comment
        self._reviewed_at = reviewed_at

    @property
    def review_id(self) -> int:
        return self._review_id

    @review_id.setter
    def review_id(self, value: int) -> None:
        self._review_id = value

    @property
    def contract_id(self) -> int:
        return self._contract_id

    @contract_id.setter
    def contract_id(self, value: int) -> None:
        self._contract_id = value

    @property
    def rating(self) -> int:
        return self._rating

    @rating.setter
    def rating(self, value: int) -> None:
        self._rating = value

    @property
    def comment(self) -> str:
        return self._comment

    @comment.setter
    def comment(self, value: str) -> None:
        self._comment = value

    @property
    def reviewed_at(self) -> datetime | None:
        return self._reviewed_at

    @reviewed_at.setter
    def reviewed_at(self, value: datetime | None) -> None:
        self._reviewed_at = value

    def __repr__(self) -> str:
        return (
            f"Review(review_id={self._review_id}, contract_id={self._contract_id}, "
            f"rating={self._rating}, comment={self._comment!r})"
        )
