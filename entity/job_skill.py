"""JobSkill junction entity class."""


class JobSkill:
    """Represents a skill required by a job."""

    def __init__(
        self,
        job_id: int = 0,
        skill_id: int = 0,
        is_mandatory: bool = True,
    ) -> None:
        self._job_id = job_id
        self._skill_id = skill_id
        self._is_mandatory = is_mandatory

    @property
    def job_id(self) -> int:
        return self._job_id

    @job_id.setter
    def job_id(self, value: int) -> None:
        self._job_id = value

    @property
    def skill_id(self) -> int:
        return self._skill_id

    @skill_id.setter
    def skill_id(self, value: int) -> None:
        self._skill_id = value

    @property
    def is_mandatory(self) -> bool:
        return self._is_mandatory

    @is_mandatory.setter
    def is_mandatory(self, value: bool) -> None:
        self._is_mandatory = value

    def __repr__(self) -> str:
        return (
            f"JobSkill(job_id={self._job_id}, skill_id={self._skill_id}, "
            f"is_mandatory={self._is_mandatory})"
        )
