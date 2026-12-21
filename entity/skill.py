"""Skill entity class."""


class Skill:
    """Represents a technical or domain skill."""

    def __init__(
        self,
        skill_id: int = 0,
        skill_name: str = "",
        category: str = "",
    ) -> None:
        self._skill_id = skill_id
        self._skill_name = skill_name
        self._category = category

    @property
    def skill_id(self) -> int:
        return self._skill_id

    @skill_id.setter
    def skill_id(self, value: int) -> None:
        self._skill_id = value

    @property
    def skill_name(self) -> str:
        return self._skill_name

    @skill_name.setter
    def skill_name(self, value: str) -> None:
        self._skill_name = value

    @property
    def category(self) -> str:
        return self._category

    @category.setter
    def category(self, value: str) -> None:
        self._category = value

    def __repr__(self) -> str:
        return f"Skill(skill_id={self._skill_id}, skill_name={self._skill_name!r}, category={self._category!r})"
