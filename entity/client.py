"""Client entity class."""

from datetime import datetime


class Client:
    """Represents a client who posts jobs on the marketplace."""

    def __init__(
        self,
        client_id: int = 0,
        full_name: str = "",
        email: str = "",
        company_name: str | None = None,
        created_at: datetime | None = None,
    ) -> None:
        self._client_id = client_id
        self._full_name = full_name
        self._email = email
        self._company_name = company_name
        self._created_at = created_at

    @property
    def client_id(self) -> int:
        return self._client_id

    @client_id.setter
    def client_id(self, value: int) -> None:
        self._client_id = value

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
    def company_name(self) -> str | None:
        return self._company_name

    @company_name.setter
    def company_name(self, value: str | None) -> None:
        self._company_name = value

    @property
    def created_at(self) -> datetime | None:
        return self._created_at

    @created_at.setter
    def created_at(self, value: datetime | None) -> None:
        self._created_at = value

    def __repr__(self) -> str:
        return (
            f"Client(client_id={self._client_id}, full_name={self._full_name!r}, "
            f"email={self._email!r}, company_name={self._company_name!r})"
        )
