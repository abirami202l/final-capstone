"""Job entity class."""

from datetime import datetime
from decimal import Decimal


class Job:
    """Represents a job posted by a client."""

    def __init__(
        self,
        job_id: int = 0,
        client_id: int = 0,
        title: str = "",
        description: str = "",
        budget: Decimal = Decimal("0.00"),
        status: str = "Open",
        created_at: datetime | None = None,
    ) -> None:
        self._job_id = job_id
        self._client_id = client_id
        self._title = title
        self._description = description
        self._budget = budget
        self._status = status
        self._created_at = created_at

    @property
    def job_id(self) -> int:
        return self._job_id

    @job_id.setter
    def job_id(self, value: int) -> None:
        self._job_id = value

    @property
    def client_id(self) -> int:
        return self._client_id

    @client_id.setter
    def client_id(self, value: int) -> None:
        self._client_id = value

    @property
    def title(self) -> str:
        return self._title

    @title.setter
    def title(self, value: str) -> None:
        self._title = value

    @property
    def description(self) -> str:
        return self._description

    @description.setter
    def description(self, value: str) -> None:
        self._description = value

    @property
    def budget(self) -> Decimal:
        return self._budget

    @budget.setter
    def budget(self, value: Decimal) -> None:
        self._budget = value

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        self._status = value

    @property
    def created_at(self) -> datetime | None:
        return self._created_at

    @created_at.setter
    def created_at(self, value: datetime | None) -> None:
        self._created_at = value

    def __repr__(self) -> str:
        return (
            f"Job(job_id={self._job_id}, client_id={self._client_id}, "
            f"title={self._title!r}, budget={self._budget}, status={self._status!r})"
        )
