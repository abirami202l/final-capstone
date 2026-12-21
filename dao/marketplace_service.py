"""Service interface (Abstract Base Class) for the marketplace."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from entity.client import Client
from entity.contract import Contract
from entity.freelancer import Freelancer
from entity.freelancer_skill import FreelancerSkill
from entity.job import Job
from entity.job_skill import JobSkill
from entity.proposal import Proposal
from entity.review import Review
from entity.skill import Skill


class IMarketplaceService(ABC):
    """Abstract service contract covering FR1-FR5, reports R1-R3, and activity logs."""

    # FR1: Register clients, freelancers, skills, and freelancer skills
    @abstractmethod
    def register_client(self, client: Client) -> Client:
        """Register a new client."""

    @abstractmethod
    def register_freelancer(self, freelancer: Freelancer) -> Freelancer:
        """Register a new freelancer."""

    @abstractmethod
    def add_skill(self, skill: Skill) -> Skill:
        """Add a skill to the skill catalog."""

    @abstractmethod
    def assign_skill_to_freelancer(
        self,
        freelancer_id: int,
        skill_id: int,
        proficiency_level: str = "Intermediate",
    ) -> FreelancerSkill:
        """Assign a skill with proficiency level to a freelancer."""

    @abstractmethod
    def list_clients(self) -> list[Client]:
        """Return all registered clients."""

    @abstractmethod
    def list_freelancers(self) -> list[Freelancer]:
        """Return all registered freelancers."""

    @abstractmethod
    def list_skills(self) -> list[Skill]:
        """Return all skills in the catalog."""

    @abstractmethod
    def get_freelancer_skills(self, freelancer_id: int) -> list[dict[str, Any]]:
        """Return skills assigned to a specific freelancer."""

    # FR2: Post jobs with required skills
    @abstractmethod
    def post_job(self, job: Job, required_skill_ids: list[int] | None = None) -> Job:
        """Post a new job and optionally attach required skills."""

    @abstractmethod
    def add_skill_to_job(
        self,
        job_id: int,
        skill_id: int,
        is_mandatory: bool = True,
    ) -> JobSkill:
        """Attach a required skill to an existing job."""

    @abstractmethod
    def list_jobs(self, status: str | None = None) -> list[Job]:
        """List jobs, optionally filtered by status."""

    @abstractmethod
    def get_job_skills(self, job_id: int) -> list[dict[str, Any]]:
        """Return skills required for a job."""

    # FR3: Submit proposals and rank freelancers by skill match
    @abstractmethod
    def submit_proposal(self, proposal: Proposal) -> Proposal:
        """Submit a freelancer proposal for a job (enforces BR2)."""

    @abstractmethod
    def list_proposals_for_job_ranked(self, job_id: int) -> list[dict[str, Any]]:
        """List proposals for a job ranked by skill match score and bid amount."""

    @abstractmethod
    def suggest_top_freelancers_for_job(
        self,
        job_id: int,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Suggest the top freelancers for a job based on skill match and rating."""

    # FR4: Accept proposal -> Contract lifecycle -> Payment with tiered commission
    @abstractmethod
    def accept_proposal(self, proposal_id: int) -> Contract:
        """Accept a proposal, reject competing ones (BR1), and create an Offered contract."""

    @abstractmethod
    def activate_contract(self, contract_id: int) -> Contract:
        """Move an Offered contract to Active status."""

    @abstractmethod
    def complete_and_pay_contract(self, contract_id: int) -> Contract:
        """Complete an Active contract and record payment with tiered commission (BR4)."""

    @abstractmethod
    def cancel_contract(self, contract_id: int) -> Contract:
        """Cancel an Offered or Active contract and its parent job."""

    @abstractmethod
    def list_contracts(self, status: str | None = None) -> list[Contract]:
        """List contracts, optionally filtered by status."""

    @abstractmethod
    def get_contract_by_id(self, contract_id: int) -> Contract:
        """Fetch a single contract by ID."""

    # FR5: Reviews
    @abstractmethod
    def add_review(self, review: Review) -> Review:
        """Record a review for a completed contract (enforces BR3)."""

    @abstractmethod
    def list_reviews_for_freelancer(self, freelancer_id: int) -> list[dict[str, Any]]:
        """Return reviews received by a freelancer."""

    # R1-R3: Reports
    @abstractmethod
    def get_top_freelancers_report(self) -> list[dict[str, Any]]:
        """R1: Top freelancers by earnings and rating."""

    @abstractmethod
    def get_job_fill_rate_report(self) -> dict[str, Any]:
        """R2: Job fill rate overall and by client."""

    @abstractmethod
    def get_skill_demand_supply_report(self) -> list[dict[str, Any]]:
        """R3: Skill demand compared with skill supply."""

    # MongoDB Activity Log queries
    @abstractmethod
    def get_recent_activity_logs(self, limit: int = 20) -> list[dict[str, Any]]:
        """Return recent MongoDB activity log entries."""

    @abstractmethod
    def find_activity_logs_by_record_id(self, record_id: int) -> list[dict[str, Any]]:
        """Find MongoDB activity log entries for a given record ID."""

    @abstractmethod
    def find_activity_logs_by_date_range(
        self,
        start_date: datetime,
        end_date: datetime,
    ) -> list[dict[str, Any]]:
        """Find MongoDB activity log entries in a date/time range."""

    @abstractmethod
    def get_activity_counts_by_operation(self) -> list[dict[str, Any]]:
        """Aggregate MongoDB activity log counts per operation type."""
