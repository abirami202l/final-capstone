"""FreelancerSkill junction entity class."""


class FreelancerSkill:
    """Represents a skill held by a freelancer with proficiency level."""

    def __init__(
        self,
        freelancer_id: int = 0,
        skill_id: int = 0,
        proficiency_level: str = "Intermediate",
    ) -> None:
        self._freelancer_id = freelancer_id
        self._skill_id = skill_id
        self._proficiency_level = proficiency_level

    @property
    def freelancer_id(self) -> int:
        return self._freelancer_id

    @freelancer_id.setter
    def freelancer_id(self, value: int) -> None:
        self._freelancer_id = value

    @property
    def skill_id(self) -> int:
        return self._skill_id

    @skill_id.setter
    def skill_id(self, value: int) -> None:
        self._skill_id = value

    @property
    def proficiency_level(self) -> str:
        return self._proficiency_level

    @proficiency_level.setter
    def proficiency_level(self, value: str) -> None:
        self._proficiency_level = value

    def __repr__(self) -> str:
        return (
            f"FreelancerSkill(freelancer_id={self._freelancer_id}, "
            f"skill_id={self._skill_id}, proficiency_level={self._proficiency_level!r})"
        )
