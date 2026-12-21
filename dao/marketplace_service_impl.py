"""Concrete SQL Server + MongoDB implementation of IMarketplaceService."""

from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import pyodbc

from dao.activity_log_dao import ActivityLogDAO
from dao.marketplace_service import IMarketplaceService
from entity.client import Client
from entity.contract import Contract
from entity.freelancer import Freelancer
from entity.freelancer_skill import FreelancerSkill
from entity.job import Job
from entity.job_skill import JobSkill
from entity.proposal import Proposal
from entity.review import Review
from entity.skill import Skill
from exception.marketplace_exceptions import (
    DatabaseConnectionException,
    DuplicateProposalException,
    InvalidContractStateException,
    InvalidInputException,
    ProposalAcceptanceException,
    RecordNotFoundException,
    ReviewNotAllowedException,
)
from util.db_connection_util import DBConnectionUtil


class MarketplaceServiceImpl(IMarketplaceService):
    """Implements marketplace operations with parameterised T-SQL and MongoDB logging."""

    BRONZE_THRESHOLD = Decimal("5000.00")
    SILVER_THRESHOLD = Decimal("20000.00")
    BRONZE_RATE = Decimal("0.1500")
    SILVER_RATE = Decimal("0.1000")
    GOLD_RATE = Decimal("0.0500")

    VALID_PROFICIENCIES = {"Beginner", "Intermediate", "Expert"}
    VALID_JOB_STATUSES = {"Open", "In Progress", "Completed", "Cancelled"}
    VALID_CONTRACT_STATUSES = {"Offered", "Active", "Completed", "Cancelled"}

    connection: pyodbc.Connection | None = None

    def __init__(
        self,
        connection: pyodbc.Connection | None = None,
        activity_log_dao: ActivityLogDAO | None = None,
        config_path: str | Path | None = None,
    ) -> None:
        self._config_path = config_path
        if connection is not None:
            MarketplaceServiceImpl.connection = connection
        self._activity_log_dao = activity_log_dao or ActivityLogDAO(config_path=config_path)

    def _get_connection(self) -> pyodbc.Connection:
        if MarketplaceServiceImpl.connection is None:
            MarketplaceServiceImpl.connection = DBConnectionUtil.get_connection(self._config_path)
        return MarketplaceServiceImpl.connection

    @classmethod
    def close_connections(cls) -> None:
        """Close the class-level SQL Server and MongoDB connections."""
        cls.connection = None
        DBConnectionUtil.close_connection()

    # ------------------------------------------------------------------
    # Pure Validation & Calculation Helpers (No Duplication)
    # ------------------------------------------------------------------
    @staticmethod
    def _require_non_empty(value: str | None, field_name: str) -> str:
        if value is None or not str(value).strip():
            raise InvalidInputException(f"{field_name} cannot be empty.")
        return str(value).strip()

    @staticmethod
    def _require_valid_email(email: str | None) -> str:
        cleaned = MarketplaceServiceImpl._require_non_empty(email, "Email")
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise InvalidInputException(f"Invalid email address: {cleaned}")
        return cleaned

    @staticmethod
    def _require_positive_int(value: int, field_name: str) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise InvalidInputException(f"{field_name} must be a positive integer.")
        return value

    @staticmethod
    def _to_positive_decimal(value: Decimal | str | int, field_name: str) -> Decimal:
        if isinstance(value, float):
            raise InvalidInputException(f"{field_name} must use Decimal, not float.")
        try:
            dec = value if isinstance(value, Decimal) else Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            raise InvalidInputException(f"{field_name} must be a valid decimal amount.") from exc
        if dec <= Decimal("0.00"):
            raise InvalidInputException(f"{field_name} must be greater than 0.")
        return dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @classmethod
    def calculate_commission_rate(cls, lifetime_earnings: Decimal) -> Decimal:
        """Determine commission rate from freelancer's lifetime earnings tier (BR4)."""
        if isinstance(lifetime_earnings, float):
            raise InvalidContractStateException("Lifetime earnings must use Decimal, not float.")
        if lifetime_earnings < Decimal("0.00"):
            raise InvalidContractStateException("Freelancer lifetime earnings cannot be negative.")
        if lifetime_earnings < cls.BRONZE_THRESHOLD:
            return cls.BRONZE_RATE
        if lifetime_earnings < cls.SILVER_THRESHOLD:
            return cls.SILVER_RATE
        return cls.GOLD_RATE

    @classmethod
    def calculate_commission_breakdown(
        cls,
        agreed_amount: Decimal,
        lifetime_earnings: Decimal,
    ) -> tuple[Decimal, Decimal, Decimal]:
        """Return (commission_rate, commission_amount, freelancer_payout) as Decimals."""
        amount = cls._to_positive_decimal(agreed_amount, "Agreed amount")
        rate = cls.calculate_commission_rate(lifetime_earnings)
        commission_amount = (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        payout = (amount - commission_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return rate, commission_amount, payout

    @staticmethod
    def calculate_skill_match_score(
        required_skill_ids: set[int],
        freelancer_skill_ids: set[int],
    ) -> Decimal:
        """Calculate percentage of required job skills matched by the freelancer."""
        if not required_skill_ids:
            return Decimal("100.00")
        matched = required_skill_ids.intersection(freelancer_skill_ids)
        score = (Decimal(len(matched)) * Decimal("100")) / Decimal(len(required_skill_ids))
        return score.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # ------------------------------------------------------------------
    # Internal DB Existence Helpers
    # ------------------------------------------------------------------
    def _ensure_exists(self, cursor: pyodbc.Cursor, table: str, id_col: str, record_id: int, label: str) -> None:
        self._require_positive_int(record_id, f"{label} ID")
        cursor.execute(f"SELECT 1 FROM dbo.{table} WHERE {id_col} = ?", (record_id,))
        if cursor.fetchone() is None:
            raise RecordNotFoundException(f"{label} with ID {record_id} was not found.")

    def _run_query(self, sql: str, params: tuple[Any, ...] = ()) -> list[Any]:
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(sql, params)
            return cursor.fetchall()
        except pyodbc.Error as exc:
            raise DatabaseConnectionException(f"Database query failed: {exc}") from exc
        finally:
            cursor.close()

    @staticmethod
    def _row_to_contract(row: Any) -> Contract:
        return Contract(
            contract_id=row.contract_id,
            proposal_id=row.proposal_id,
            agreed_amount=Decimal(str(row.agreed_amount)),
            commission_rate=Decimal(str(row.commission_rate)) if row.commission_rate is not None else None,
            commission_amount=Decimal(str(row.commission_amount)) if row.commission_amount is not None else None,
            freelancer_payout=Decimal(str(row.freelancer_payout)) if row.freelancer_payout is not None else None,
            status=row.status,
            payment_status=row.payment_status,
            created_at=row.created_at,
            completed_at=row.completed_at,
            paid_at=row.paid_at,
        )

    # ------------------------------------------------------------------
    # FR1: Clients, Freelancers, Skills & Freelancer Skills
    # ------------------------------------------------------------------
    def register_client(self, client: Client) -> Client:
        full_name = self._require_non_empty(client.full_name, "Client full name")
        email = self._require_valid_email(client.email)
        company_name = client.company_name.strip() if client.company_name and client.company_name.strip() else None

        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT 1 FROM dbo.clients WHERE email = ?", (email,))
            if cursor.fetchone() is not None:
                raise InvalidInputException(f"A client with email '{email}' is already registered.")

            cursor.execute(
                """
                INSERT INTO dbo.clients (full_name, email, company_name)
                OUTPUT INSERTED.client_id, INSERTED.created_at
                VALUES (?, ?, ?)
                """,
                (full_name, email, company_name),
            )
            row = cursor.fetchone()
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to register client: {exc}") from exc
        finally:
            cursor.close()

        client.client_id = int(row.client_id)
        client.full_name = full_name
        client.email = email
        client.company_name = company_name
        client.created_at = row.created_at

        self._activity_log_dao.log_activity(
            operation_name="REGISTER_CLIENT",
            related_record_id=client.client_id,
            performed_by="PlatformAdmin",
            details={"full_name": full_name, "email": email, "company_name": company_name},
        )
        return client

    def register_freelancer(self, freelancer: Freelancer) -> Freelancer:
        full_name = self._require_non_empty(freelancer.full_name, "Freelancer full name")
        email = self._require_valid_email(freelancer.email)
        hourly_rate = self._to_positive_decimal(freelancer.hourly_rate, "Hourly rate")
        lifetime_earnings = (
            freelancer.lifetime_earnings
            if isinstance(freelancer.lifetime_earnings, Decimal)
            else Decimal(str(freelancer.lifetime_earnings))
        )
        if lifetime_earnings < Decimal("0.00"):
            raise InvalidInputException("Lifetime earnings cannot be negative.")

        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT 1 FROM dbo.freelancers WHERE email = ?", (email,))
            if cursor.fetchone() is not None:
                raise InvalidInputException(f"A freelancer with email '{email}' is already registered.")

            cursor.execute(
                """
                INSERT INTO dbo.freelancers (full_name, email, hourly_rate, lifetime_earnings)
                OUTPUT INSERTED.freelancer_id, INSERTED.created_at
                VALUES (?, ?, ?, ?)
                """,
                (full_name, email, hourly_rate, lifetime_earnings),
            )
            row = cursor.fetchone()
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to register freelancer: {exc}") from exc
        finally:
            cursor.close()

        freelancer.freelancer_id = int(row.freelancer_id)
        freelancer.full_name = full_name
        freelancer.email = email
        freelancer.hourly_rate = hourly_rate
        freelancer.lifetime_earnings = lifetime_earnings
        freelancer.created_at = row.created_at

        self._activity_log_dao.log_activity(
            operation_name="REGISTER_FREELANCER",
            related_record_id=freelancer.freelancer_id,
            performed_by="PlatformAdmin",
            details={"full_name": full_name, "email": email, "hourly_rate": str(hourly_rate)},
        )
        return freelancer

    def add_skill(self, skill: Skill) -> Skill:
        skill_name = self._require_non_empty(skill.skill_name, "Skill name")
        category = self._require_non_empty(skill.category, "Skill category")

        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT skill_id FROM dbo.skills WHERE skill_name = ?", (skill_name,))
            if cursor.fetchone() is not None:
                raise InvalidInputException(f"Skill '{skill_name}' already exists.")

            cursor.execute(
                """
                INSERT INTO dbo.skills (skill_name, category)
                OUTPUT INSERTED.skill_id
                VALUES (?, ?)
                """,
                (skill_name, category),
            )
            row = cursor.fetchone()
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to add skill: {exc}") from exc
        finally:
            cursor.close()

        skill.skill_id = int(row.skill_id)
        skill.skill_name = skill_name
        skill.category = category

        self._activity_log_dao.log_activity(
            operation_name="ADD_SKILL",
            related_record_id=skill.skill_id,
            performed_by="PlatformAdmin",
            details={"skill_name": skill_name, "category": category},
        )
        return skill

    def assign_skill_to_freelancer(
        self,
        freelancer_id: int,
        skill_id: int,
        proficiency_level: str = "Intermediate",
    ) -> FreelancerSkill:
        proficiency = self._require_non_empty(proficiency_level, "Proficiency level").title()
        if proficiency not in self.VALID_PROFICIENCIES:
            raise InvalidInputException(
                f"Proficiency must be one of {sorted(self.VALID_PROFICIENCIES)}."
            )

        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            self._ensure_exists(cursor, "freelancers", "freelancer_id", freelancer_id, "Freelancer")
            self._ensure_exists(cursor, "skills", "skill_id", skill_id, "Skill")

            cursor.execute(
                "SELECT 1 FROM dbo.freelancer_skills WHERE freelancer_id = ? AND skill_id = ?",
                (freelancer_id, skill_id),
            )
            if cursor.fetchone() is not None:
                cursor.execute(
                    """
                    UPDATE dbo.freelancer_skills
                    SET proficiency_level = ?
                    WHERE freelancer_id = ? AND skill_id = ?
                    """,
                    (proficiency, freelancer_id, skill_id),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO dbo.freelancer_skills (freelancer_id, skill_id, proficiency_level)
                    VALUES (?, ?, ?)
                    """,
                    (freelancer_id, skill_id, proficiency),
                )
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to assign skill to freelancer: {exc}") from exc
        finally:
            cursor.close()

        self._activity_log_dao.log_activity(
            operation_name="ASSIGN_FREELANCER_SKILL",
            related_record_id=freelancer_id,
            performed_by=f"Freelancer#{freelancer_id}",
            details={"skill_id": skill_id, "proficiency_level": proficiency},
        )
        return FreelancerSkill(
            freelancer_id=freelancer_id,
            skill_id=skill_id,
            proficiency_level=proficiency,
        )

    def list_clients(self) -> list[Client]:
        rows = self._run_query(
            "SELECT client_id, full_name, email, company_name, created_at FROM dbo.clients ORDER BY client_id"
        )
        return [
            Client(
                client_id=r.client_id,
                full_name=r.full_name,
                email=r.email,
                company_name=r.company_name,
                created_at=r.created_at,
            )
            for r in rows
        ]

    def list_freelancers(self) -> list[Freelancer]:
        rows = self._run_query(
            """
            SELECT freelancer_id, full_name, email, hourly_rate, lifetime_earnings, created_at
            FROM dbo.freelancers
            ORDER BY freelancer_id
            """
        )
        return [
            Freelancer(
                freelancer_id=r.freelancer_id,
                full_name=r.full_name,
                email=r.email,
                hourly_rate=Decimal(str(r.hourly_rate)),
                lifetime_earnings=Decimal(str(r.lifetime_earnings)),
                created_at=r.created_at,
            )
            for r in rows
        ]

    def list_skills(self) -> list[Skill]:
        rows = self._run_query(
            "SELECT skill_id, skill_name, category FROM dbo.skills ORDER BY skill_id"
        )
        return [Skill(skill_id=r.skill_id, skill_name=r.skill_name, category=r.category) for r in rows]

    def get_freelancer_skills(self, freelancer_id: int) -> list[dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            self._ensure_exists(cursor, "freelancers", "freelancer_id", freelancer_id, "Freelancer")
            cursor.execute(
                """
                SELECT s.skill_id, s.skill_name, s.category, fs.proficiency_level
                FROM dbo.freelancer_skills fs
                JOIN dbo.skills s ON s.skill_id = fs.skill_id
                WHERE fs.freelancer_id = ?
                ORDER BY s.skill_name
                """,
                (freelancer_id,),
            )
            return [
                {
                    "skill_id": r.skill_id,
                    "skill_name": r.skill_name,
                    "category": r.category,
                    "proficiency_level": r.proficiency_level,
                }
                for r in cursor.fetchall()
            ]
        finally:
            cursor.close()

    # ------------------------------------------------------------------
    # FR2: Jobs & Required Skills
    # ------------------------------------------------------------------
    def post_job(self, job: Job, required_skill_ids: list[int] | None = None) -> Job:
        title = self._require_non_empty(job.title, "Job title")
        description = self._require_non_empty(job.description, "Job description")
        budget = self._to_positive_decimal(job.budget, "Job budget")
        skill_ids = list(dict.fromkeys(required_skill_ids or []))

        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            self._ensure_exists(cursor, "clients", "client_id", job.client_id, "Client")
            for sid in skill_ids:
                self._ensure_exists(cursor, "skills", "skill_id", sid, "Skill")

            cursor.execute(
                """
                INSERT INTO dbo.jobs (client_id, title, description, budget, status)
                OUTPUT INSERTED.job_id, INSERTED.created_at
                VALUES (?, ?, ?, ?, 'Open')
                """,
                (job.client_id, title, description, budget),
            )
            row = cursor.fetchone()
            new_job_id = int(row.job_id)

            for sid in skill_ids:
                cursor.execute(
                    "INSERT INTO dbo.job_skills (job_id, skill_id, is_mandatory) VALUES (?, ?, 1)",
                    (new_job_id, sid),
                )
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to post job: {exc}") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()

        job.job_id = new_job_id
        job.title = title
        job.description = description
        job.budget = budget
        job.status = "Open"
        job.created_at = row.created_at

        self._activity_log_dao.log_activity(
            operation_name="POST_JOB",
            related_record_id=job.job_id,
            performed_by=f"Client#{job.client_id}",
            details={"title": title, "budget": str(budget), "skill_ids": skill_ids},
        )
        return job

    def add_skill_to_job(
        self,
        job_id: int,
        skill_id: int,
        is_mandatory: bool = True,
    ) -> JobSkill:
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            self._ensure_exists(cursor, "jobs", "job_id", job_id, "Job")
            self._ensure_exists(cursor, "skills", "skill_id", skill_id, "Skill")

            cursor.execute(
                "SELECT 1 FROM dbo.job_skills WHERE job_id = ? AND skill_id = ?",
                (job_id, skill_id),
            )
            if cursor.fetchone() is not None:
                cursor.execute(
                    "UPDATE dbo.job_skills SET is_mandatory = ? WHERE job_id = ? AND skill_id = ?",
                    (1 if is_mandatory else 0, job_id, skill_id),
                )
            else:
                cursor.execute(
                    "INSERT INTO dbo.job_skills (job_id, skill_id, is_mandatory) VALUES (?, ?, ?)",
                    (job_id, skill_id, 1 if is_mandatory else 0),
                )
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to add skill to job: {exc}") from exc
        finally:
            cursor.close()

        self._activity_log_dao.log_activity(
            operation_name="ADD_JOB_SKILL",
            related_record_id=job_id,
            performed_by="Client",
            details={"skill_id": skill_id, "is_mandatory": is_mandatory},
        )
        return JobSkill(job_id=job_id, skill_id=skill_id, is_mandatory=is_mandatory)

    def list_jobs(self, status: str | None = None) -> list[Job]:
        if status is not None:
            cleaned_status = self._require_non_empty(status, "Job status")
            if cleaned_status not in self.VALID_JOB_STATUSES:
                raise InvalidInputException(
                    f"Job status must be one of {sorted(self.VALID_JOB_STATUSES)}."
                )
            rows = self._run_query(
                """
                SELECT job_id, client_id, title, description, budget, status, created_at
                FROM dbo.jobs
                WHERE status = ?
                ORDER BY job_id
                """,
                (cleaned_status,),
            )
        else:
            rows = self._run_query(
                """
                SELECT job_id, client_id, title, description, budget, status, created_at
                FROM dbo.jobs
                ORDER BY job_id
                """
            )
        return [
            Job(
                job_id=r.job_id,
                client_id=r.client_id,
                title=r.title,
                description=r.description,
                budget=Decimal(str(r.budget)),
                status=r.status,
                created_at=r.created_at,
            )
            for r in rows
        ]

    def get_job_skills(self, job_id: int) -> list[dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            self._ensure_exists(cursor, "jobs", "job_id", job_id, "Job")
            cursor.execute(
                """
                SELECT s.skill_id, s.skill_name, s.category, js.is_mandatory
                FROM dbo.job_skills js
                JOIN dbo.skills s ON s.skill_id = js.skill_id
                WHERE js.job_id = ?
                ORDER BY s.skill_name
                """,
                (job_id,),
            )
            return [
                {
                    "skill_id": r.skill_id,
                    "skill_name": r.skill_name,
                    "category": r.category,
                    "is_mandatory": bool(r.is_mandatory),
                }
                for r in cursor.fetchall()
            ]
        finally:
            cursor.close()

    # ------------------------------------------------------------------
    # FR3: Proposals & Skill Match Ranking
    # ------------------------------------------------------------------
    def submit_proposal(self, proposal: Proposal) -> Proposal:
        cover_letter = self._require_non_empty(proposal.cover_letter, "Cover letter")
        bid_amount = self._to_positive_decimal(proposal.bid_amount, "Bid amount")

        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            self._require_positive_int(proposal.job_id, "Job ID")
            self._require_positive_int(proposal.freelancer_id, "Freelancer ID")

            cursor.execute("SELECT job_id, status FROM dbo.jobs WHERE job_id = ?", (proposal.job_id,))
            job_row = cursor.fetchone()
            if job_row is None:
                raise RecordNotFoundException(f"Job with ID {proposal.job_id} was not found.")
            if job_row.status != "Open":
                raise ProposalAcceptanceException(
                    f"Cannot submit proposal: Job {proposal.job_id} is '{job_row.status}', not 'Open'."
                )

            self._ensure_exists(
                cursor, "freelancers", "freelancer_id", proposal.freelancer_id, "Freelancer"
            )

            # BR2: Only one proposal per freelancer per job
            cursor.execute(
                "SELECT proposal_id FROM dbo.proposals WHERE job_id = ? AND freelancer_id = ?",
                (proposal.job_id, proposal.freelancer_id),
            )
            if cursor.fetchone() is not None:
                raise DuplicateProposalException(
                    f"Freelancer {proposal.freelancer_id} has already submitted a proposal for Job {proposal.job_id}."
                )

            cursor.execute("SELECT skill_id FROM dbo.job_skills WHERE job_id = ?", (proposal.job_id,))
            job_skill_ids = {r.skill_id for r in cursor.fetchall()}

            cursor.execute(
                "SELECT skill_id FROM dbo.freelancer_skills WHERE freelancer_id = ?",
                (proposal.freelancer_id,),
            )
            freelancer_skill_ids = {r.skill_id for r in cursor.fetchall()}

            match_score = self.calculate_skill_match_score(job_skill_ids, freelancer_skill_ids)

            cursor.execute(
                """
                INSERT INTO dbo.proposals
                    (job_id, freelancer_id, bid_amount, cover_letter, skill_match_score, status)
                OUTPUT INSERTED.proposal_id, INSERTED.submitted_at
                VALUES (?, ?, ?, ?, ?, 'Pending')
                """,
                (proposal.job_id, proposal.freelancer_id, bid_amount, cover_letter, match_score),
            )
            row = cursor.fetchone()
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to submit proposal: {exc}") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()

        proposal.proposal_id = int(row.proposal_id)
        proposal.bid_amount = bid_amount
        proposal.cover_letter = cover_letter
        proposal.skill_match_score = match_score
        proposal.status = "Pending"
        proposal.submitted_at = row.submitted_at

        self._activity_log_dao.log_activity(
            operation_name="SUBMIT_PROPOSAL",
            related_record_id=proposal.proposal_id,
            performed_by=f"Freelancer#{proposal.freelancer_id}",
            details={
                "job_id": proposal.job_id,
                "bid_amount": str(bid_amount),
                "skill_match_score": str(match_score),
            },
        )
        return proposal

    def list_proposals_for_job_ranked(self, job_id: int) -> list[dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            self._ensure_exists(cursor, "jobs", "job_id", job_id, "Job")
            cursor.execute(
                """
                SELECT
                    p.proposal_id,
                    p.job_id,
                    p.freelancer_id,
                    f.full_name AS freelancer_name,
                    f.hourly_rate,
                    p.bid_amount,
                    p.skill_match_score,
                    p.status,
                    p.cover_letter,
                    p.submitted_at
                FROM dbo.proposals p
                JOIN dbo.freelancers f ON f.freelancer_id = p.freelancer_id
                WHERE p.job_id = ?
                ORDER BY p.skill_match_score DESC, p.bid_amount ASC, p.proposal_id ASC
                """,
                (job_id,),
            )
            return [
                {
                    "proposal_id": r.proposal_id,
                    "job_id": r.job_id,
                    "freelancer_id": r.freelancer_id,
                    "freelancer_name": r.freelancer_name,
                    "hourly_rate": Decimal(str(r.hourly_rate)),
                    "bid_amount": Decimal(str(r.bid_amount)),
                    "skill_match_score": Decimal(str(r.skill_match_score)),
                    "status": r.status,
                    "cover_letter": r.cover_letter,
                    "submitted_at": r.submitted_at,
                }
                for r in cursor.fetchall()
            ]
        finally:
            cursor.close()

    def suggest_top_freelancers_for_job(
        self,
        job_id: int,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Optional Extra: suggest top freelancers ranked by skill match and rating."""
        self._require_positive_int(limit, "Limit")
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            self._ensure_exists(cursor, "jobs", "job_id", job_id, "Job")
            cursor.execute(
                """
                WITH job_req AS (
                    SELECT COUNT(*) AS req_count
                    FROM dbo.job_skills
                    WHERE job_id = ?
                )
                SELECT TOP (?)
                    f.freelancer_id,
                    f.full_name,
                    f.hourly_rate,
                    f.lifetime_earnings,
                    COUNT(DISTINCT js.skill_id) AS matched_skills,
                    jr.req_count AS required_skills,
                    CAST(
                        CASE WHEN jr.req_count = 0 THEN 100.00
                             ELSE (COUNT(DISTINCT js.skill_id) * 100.0) / jr.req_count
                        END
                    AS DECIMAL(5, 2)) AS skill_match_score,
                    COALESCE(CAST(AVG(CAST(r.rating AS DECIMAL(4, 2))) AS DECIMAL(4, 2)), 0.00) AS avg_rating
                FROM dbo.freelancers f
                CROSS JOIN job_req jr
                LEFT JOIN dbo.freelancer_skills fs ON fs.freelancer_id = f.freelancer_id
                LEFT JOIN dbo.job_skills js ON js.job_id = ? AND js.skill_id = fs.skill_id
                LEFT JOIN dbo.proposals p ON p.freelancer_id = f.freelancer_id
                LEFT JOIN dbo.contracts c ON c.proposal_id = p.proposal_id
                LEFT JOIN dbo.reviews r ON r.contract_id = c.contract_id
                GROUP BY f.freelancer_id, f.full_name, f.hourly_rate, f.lifetime_earnings, jr.req_count
                ORDER BY skill_match_score DESC, avg_rating DESC, f.hourly_rate ASC
                """,
                (job_id, limit, job_id),
            )
            return [
                {
                    "freelancer_id": r.freelancer_id,
                    "full_name": r.full_name,
                    "hourly_rate": Decimal(str(r.hourly_rate)),
                    "lifetime_earnings": Decimal(str(r.lifetime_earnings)),
                    "matched_skills": r.matched_skills,
                    "required_skills": r.required_skills,
                    "skill_match_score": Decimal(str(r.skill_match_score)),
                    "avg_rating": Decimal(str(r.avg_rating)),
                }
                for r in cursor.fetchall()
            ]
        finally:
            cursor.close()

    # ------------------------------------------------------------------
    # FR4: Accept Proposal, Contract Lifecycle & Tiered Commission Payment
    # ------------------------------------------------------------------
    def accept_proposal(self, proposal_id: int) -> Contract:
        self._require_positive_int(proposal_id, "Proposal ID")
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                SELECT p.proposal_id, p.job_id, p.freelancer_id, p.bid_amount, p.status,
                       j.status AS job_status, j.client_id
                FROM dbo.proposals p
                JOIN dbo.jobs j ON j.job_id = p.job_id
                WHERE p.proposal_id = ?
                """,
                (proposal_id,),
            )
            target = cursor.fetchone()
            if target is None:
                raise RecordNotFoundException(f"Proposal with ID {proposal_id} was not found.")

            # BR1: Only one proposal can be accepted per job
            cursor.execute(
                "SELECT proposal_id FROM dbo.proposals WHERE job_id = ? AND status = 'Accepted'",
                (target.job_id,),
            )
            existing_accepted = cursor.fetchone()
            if existing_accepted is not None:
                raise ProposalAcceptanceException(
                    f"Job {target.job_id} already has an accepted proposal (ID {existing_accepted.proposal_id})."
                )
            if target.status != "Pending":
                raise ProposalAcceptanceException(
                    f"Proposal {proposal_id} cannot be accepted because its status is '{target.status}'."
                )
            if target.job_status != "Open":
                raise ProposalAcceptanceException(
                    f"Job {target.job_id} is '{target.job_status}' and cannot accept proposals."
                )

            # Multi-table transaction: accept target, reject others, update job, create contract
            cursor.execute(
                "UPDATE dbo.proposals SET status = 'Accepted' WHERE proposal_id = ?",
                (proposal_id,),
            )
            cursor.execute(
                "UPDATE dbo.proposals SET status = 'Rejected' WHERE job_id = ? AND proposal_id <> ?",
                (target.job_id, proposal_id),
            )
            cursor.execute(
                "UPDATE dbo.jobs SET status = 'In Progress' WHERE job_id = ?",
                (target.job_id,),
            )
            cursor.execute(
                """
                INSERT INTO dbo.contracts (proposal_id, agreed_amount, status, payment_status)
                OUTPUT INSERTED.contract_id, INSERTED.proposal_id, INSERTED.agreed_amount,
                       INSERTED.commission_rate, INSERTED.commission_amount, INSERTED.freelancer_payout,
                       INSERTED.status, INSERTED.payment_status, INSERTED.created_at,
                       INSERTED.completed_at, INSERTED.paid_at
                VALUES (?, ?, 'Offered', 'Unpaid')
                """,
                (proposal_id, target.bid_amount),
            )
            contract_row = cursor.fetchone()
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to accept proposal: {exc}") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()

        contract = self._row_to_contract(contract_row)
        self._activity_log_dao.log_activity(
            operation_name="ACCEPT_PROPOSAL",
            related_record_id=contract.contract_id,
            performed_by=f"Client#{target.client_id}",
            details={
                "proposal_id": proposal_id,
                "job_id": target.job_id,
                "freelancer_id": target.freelancer_id,
                "agreed_amount": str(contract.agreed_amount),
            },
        )
        return contract

    def activate_contract(self, contract_id: int) -> Contract:
        self._require_positive_int(contract_id, "Contract ID")
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT contract_id, status FROM dbo.contracts WHERE contract_id = ?", (contract_id,))
            row = cursor.fetchone()
            if row is None:
                raise RecordNotFoundException(f"Contract with ID {contract_id} was not found.")
            if row.status != "Offered":
                raise InvalidContractStateException(
                    f"Contract {contract_id} must be 'Offered' to activate (current status: '{row.status}')."
                )

            cursor.execute(
                """
                UPDATE dbo.contracts
                SET status = 'Active'
                OUTPUT INSERTED.contract_id, INSERTED.proposal_id, INSERTED.agreed_amount,
                       INSERTED.commission_rate, INSERTED.commission_amount, INSERTED.freelancer_payout,
                       INSERTED.status, INSERTED.payment_status, INSERTED.created_at,
                       INSERTED.completed_at, INSERTED.paid_at
                WHERE contract_id = ?
                """,
                (contract_id,),
            )
            updated_row = cursor.fetchone()
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to activate contract: {exc}") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()

        contract = self._row_to_contract(updated_row)
        self._activity_log_dao.log_activity(
            operation_name="ACTIVATE_CONTRACT",
            related_record_id=contract.contract_id,
            performed_by="Freelancer",
            details={"status": contract.status},
        )
        return contract

    def complete_and_pay_contract(self, contract_id: int) -> Contract:
        self._require_positive_int(contract_id, "Contract ID")
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                SELECT c.contract_id, c.proposal_id, c.agreed_amount, c.status, c.payment_status,
                       p.job_id, p.freelancer_id, f.lifetime_earnings, j.client_id
                FROM dbo.contracts c
                JOIN dbo.proposals p ON p.proposal_id = c.proposal_id
                JOIN dbo.freelancers f ON f.freelancer_id = p.freelancer_id
                JOIN dbo.jobs j ON j.job_id = p.job_id
                WHERE c.contract_id = ?
                """,
                (contract_id,),
            )
            row = cursor.fetchone()
            if row is None:
                raise RecordNotFoundException(f"Contract with ID {contract_id} was not found.")
            if row.payment_status == "Paid" or row.status == "Completed":
                raise InvalidContractStateException(
                    f"Contract {contract_id} is already completed and paid."
                )
            if row.status != "Active":
                raise InvalidContractStateException(
                    f"Contract {contract_id} must be 'Active' before completion and payment (current: '{row.status}')."
                )

            agreed_amount = Decimal(str(row.agreed_amount))
            lifetime_earnings = Decimal(str(row.lifetime_earnings))
            rate, commission_amount, payout = self.calculate_commission_breakdown(
                agreed_amount, lifetime_earnings
            )

            cursor.execute(
                """
                UPDATE dbo.contracts
                SET status = 'Completed',
                    payment_status = 'Paid',
                    commission_rate = ?,
                    commission_amount = ?,
                    freelancer_payout = ?,
                    completed_at = SYSDATETIME(),
                    paid_at = SYSDATETIME()
                OUTPUT INSERTED.contract_id, INSERTED.proposal_id, INSERTED.agreed_amount,
                       INSERTED.commission_rate, INSERTED.commission_amount, INSERTED.freelancer_payout,
                       INSERTED.status, INSERTED.payment_status, INSERTED.created_at,
                       INSERTED.completed_at, INSERTED.paid_at
                WHERE contract_id = ?
                """,
                (rate, commission_amount, payout, contract_id),
            )
            updated_row = cursor.fetchone()

            cursor.execute(
                "UPDATE dbo.jobs SET status = 'Completed' WHERE job_id = ?",
                (row.job_id,),
            )
            cursor.execute(
                "UPDATE dbo.freelancers SET lifetime_earnings = lifetime_earnings + ? WHERE freelancer_id = ?",
                (payout, row.freelancer_id),
            )
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to complete and pay contract: {exc}") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()

        contract = self._row_to_contract(updated_row)
        self._activity_log_dao.log_activity(
            operation_name="COMPLETE_AND_PAY_CONTRACT",
            related_record_id=contract.contract_id,
            performed_by=f"Client#{row.client_id}",
            details={
                "freelancer_id": row.freelancer_id,
                "agreed_amount": str(agreed_amount),
                "commission_rate": str(rate),
                "commission_amount": str(commission_amount),
                "freelancer_payout": str(payout),
            },
        )
        return contract

    def cancel_contract(self, contract_id: int) -> Contract:
        self._require_positive_int(contract_id, "Contract ID")
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                SELECT c.contract_id, c.status, p.job_id
                FROM dbo.contracts c
                JOIN dbo.proposals p ON p.proposal_id = c.proposal_id
                WHERE c.contract_id = ?
                """,
                (contract_id,),
            )
            row = cursor.fetchone()
            if row is None:
                raise RecordNotFoundException(f"Contract with ID {contract_id} was not found.")
            if row.status not in {"Offered", "Active"}:
                raise InvalidContractStateException(
                    f"Cannot cancel contract {contract_id} from status '{row.status}'."
                )

            cursor.execute(
                """
                UPDATE dbo.contracts
                SET status = 'Cancelled'
                OUTPUT INSERTED.contract_id, INSERTED.proposal_id, INSERTED.agreed_amount,
                       INSERTED.commission_rate, INSERTED.commission_amount, INSERTED.freelancer_payout,
                       INSERTED.status, INSERTED.payment_status, INSERTED.created_at,
                       INSERTED.completed_at, INSERTED.paid_at
                WHERE contract_id = ?
                """,
                (contract_id,),
            )
            updated_row = cursor.fetchone()
            cursor.execute("UPDATE dbo.jobs SET status = 'Cancelled' WHERE job_id = ?", (row.job_id,))
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to cancel contract: {exc}") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()

        contract = self._row_to_contract(updated_row)
        self._activity_log_dao.log_activity(
            operation_name="CANCEL_CONTRACT",
            related_record_id=contract.contract_id,
            performed_by="PlatformAdmin",
            details={"job_id": row.job_id, "status": "Cancelled"},
        )
        return contract

    def list_contracts(self, status: str | None = None) -> list[Contract]:
        base_select = """
            SELECT contract_id, proposal_id, agreed_amount, commission_rate,
                   commission_amount, freelancer_payout, status, payment_status,
                   created_at, completed_at, paid_at
            FROM dbo.contracts
        """
        if status is not None:
            cleaned = self._require_non_empty(status, "Contract status")
            if cleaned not in self.VALID_CONTRACT_STATUSES:
                raise InvalidInputException(
                    f"Contract status must be one of {sorted(self.VALID_CONTRACT_STATUSES)}."
                )
            rows = self._run_query(f"{base_select} WHERE status = ? ORDER BY contract_id", (cleaned,))
        else:
            rows = self._run_query(f"{base_select} ORDER BY contract_id")
        return [self._row_to_contract(r) for r in rows]

    def get_contract_by_id(self, contract_id: int) -> Contract:
        self._require_positive_int(contract_id, "Contract ID")
        rows = self._run_query(
            """
            SELECT contract_id, proposal_id, agreed_amount, commission_rate,
                   commission_amount, freelancer_payout, status, payment_status,
                   created_at, completed_at, paid_at
            FROM dbo.contracts
            WHERE contract_id = ?
            """,
            (contract_id,),
        )
        if not rows:
            raise RecordNotFoundException(f"Contract with ID {contract_id} was not found.")
        return self._row_to_contract(rows[0])

    # ------------------------------------------------------------------
    # FR5: Reviews (BR3)
    # ------------------------------------------------------------------
    def add_review(self, review: Review) -> Review:
        self._require_positive_int(review.contract_id, "Contract ID")
        comment = self._require_non_empty(review.comment, "Review comment")
        if not isinstance(review.rating, int) or isinstance(review.rating, bool) or not (1 <= review.rating <= 5):
            raise InvalidInputException("Rating must be an integer between 1 and 5.")

        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                SELECT c.contract_id, c.status, j.client_id
                FROM dbo.contracts c
                JOIN dbo.proposals p ON p.proposal_id = c.proposal_id
                JOIN dbo.jobs j ON j.job_id = p.job_id
                WHERE c.contract_id = ?
                """,
                (review.contract_id,),
            )
            contract_row = cursor.fetchone()
            if contract_row is None:
                raise RecordNotFoundException(f"Contract with ID {review.contract_id} was not found.")

            # BR3: Review only allowed after contract completion
            if contract_row.status != "Completed":
                raise ReviewNotAllowedException(
                    f"Cannot review contract {review.contract_id}: contract status is '{contract_row.status}', must be 'Completed'."
                )

            # BR3: Only one review per contract
            cursor.execute(
                "SELECT review_id FROM dbo.reviews WHERE contract_id = ?",
                (review.contract_id,),
            )
            if cursor.fetchone() is not None:
                raise ReviewNotAllowedException(
                    f"Contract {review.contract_id} has already been reviewed."
                )

            cursor.execute(
                """
                INSERT INTO dbo.reviews (contract_id, rating, comment)
                OUTPUT INSERTED.review_id, INSERTED.reviewed_at
                VALUES (?, ?, ?)
                """,
                (review.contract_id, review.rating, comment),
            )
            row = cursor.fetchone()
            conn.commit()
        except pyodbc.Error as exc:
            conn.rollback()
            raise DatabaseConnectionException(f"Failed to submit review: {exc}") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()

        review.review_id = int(row.review_id)
        review.comment = comment
        review.reviewed_at = row.reviewed_at

        self._activity_log_dao.log_activity(
            operation_name="ADD_REVIEW",
            related_record_id=review.review_id,
            performed_by=f"Client#{contract_row.client_id}",
            details={"contract_id": review.contract_id, "rating": review.rating},
        )
        return review

    def list_reviews_for_freelancer(self, freelancer_id: int) -> list[dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            self._ensure_exists(cursor, "freelancers", "freelancer_id", freelancer_id, "Freelancer")
            cursor.execute(
                """
                SELECT r.review_id, r.contract_id, j.title AS job_title, r.rating, r.comment, r.reviewed_at
                FROM dbo.reviews r
                JOIN dbo.contracts c ON c.contract_id = r.contract_id
                JOIN dbo.proposals p ON p.proposal_id = c.proposal_id
                JOIN dbo.jobs j ON j.job_id = p.job_id
                WHERE p.freelancer_id = ?
                ORDER BY r.reviewed_at DESC
                """,
                (freelancer_id,),
            )
            return [
                {
                    "review_id": r.review_id,
                    "contract_id": r.contract_id,
                    "job_title": r.job_title,
                    "rating": r.rating,
                    "comment": r.comment,
                    "reviewed_at": r.reviewed_at,
                }
                for r in cursor.fetchall()
            ]
        finally:
            cursor.close()

    # ------------------------------------------------------------------
    # R1-R3: Reports
    # ------------------------------------------------------------------
    def get_top_freelancers_report(self) -> list[dict[str, Any]]:
        rows = self._run_query(
            """
            SELECT freelancer_id, full_name, email, hourly_rate, lifetime_earnings,
                   completed_contracts, total_net_payouts,
                   COALESCE(average_rating, 0.00) AS average_rating, review_count
            FROM dbo.vw_top_freelancers
            ORDER BY lifetime_earnings DESC, average_rating DESC, completed_contracts DESC
            """
        )
        return [
            {
                "freelancer_id": r.freelancer_id,
                "full_name": r.full_name,
                "email": r.email,
                "hourly_rate": Decimal(str(r.hourly_rate)),
                "lifetime_earnings": Decimal(str(r.lifetime_earnings)),
                "completed_contracts": r.completed_contracts,
                "total_net_payouts": Decimal(str(r.total_net_payouts)),
                "average_rating": Decimal(str(r.average_rating)),
                "review_count": r.review_count,
            }
            for r in rows
        ]

    def get_job_fill_rate_report(self) -> dict[str, Any]:
        summary_rows = self._run_query(
            """
            SELECT total_jobs, open_jobs, filled_jobs, completed_jobs, cancelled_jobs, fill_rate_percent
            FROM dbo.vw_job_fill_rate
            """
        )
        client_rows = self._run_query(
            """
            SELECT
                c.client_id,
                c.full_name AS client_name,
                c.company_name,
                COUNT(j.job_id) AS total_jobs,
                SUM(CASE WHEN j.status IN ('In Progress', 'Completed') THEN 1 ELSE 0 END) AS filled_jobs,
                CAST(
                    CASE WHEN COUNT(j.job_id) = 0 THEN 0.00
                         ELSE (SUM(CASE WHEN j.status IN ('In Progress', 'Completed') THEN 1 ELSE 0 END) * 100.0) / COUNT(j.job_id)
                    END
                AS DECIMAL(5, 2)) AS fill_rate_percent
            FROM dbo.clients c
            LEFT JOIN dbo.jobs j ON j.client_id = c.client_id
            GROUP BY c.client_id, c.full_name, c.company_name
            ORDER BY fill_rate_percent DESC, total_jobs DESC
            """
        )
        s = summary_rows[0]
        return {
            "summary": {
                "total_jobs": s.total_jobs,
                "open_jobs": s.open_jobs,
                "filled_jobs": s.filled_jobs,
                "completed_jobs": s.completed_jobs,
                "cancelled_jobs": s.cancelled_jobs,
                "fill_rate_percent": Decimal(str(s.fill_rate_percent)),
            },
            "by_client": [
                {
                    "client_id": r.client_id,
                    "client_name": r.client_name,
                    "company_name": r.company_name,
                    "total_jobs": r.total_jobs,
                    "filled_jobs": r.filled_jobs,
                    "fill_rate_percent": Decimal(str(r.fill_rate_percent)),
                }
                for r in client_rows
            ],
        }

    def get_skill_demand_supply_report(self) -> list[dict[str, Any]]:
        rows = self._run_query(
            """
            SELECT skill_id, skill_name, category, demand_job_count,
                   supply_freelancer_count, supply_surplus_or_gap
            FROM dbo.vw_skill_demand_supply
            ORDER BY demand_job_count DESC, supply_freelancer_count DESC
            """
        )
        return [
            {
                "skill_id": r.skill_id,
                "skill_name": r.skill_name,
                "category": r.category,
                "demand_job_count": r.demand_job_count,
                "supply_freelancer_count": r.supply_freelancer_count,
                "supply_surplus_or_gap": r.supply_surplus_or_gap,
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # MongoDB Activity Log Delegations
    # ------------------------------------------------------------------
    def get_recent_activity_logs(self, limit: int = 20) -> list[dict[str, Any]]:
        return self._activity_log_dao.find_recent(limit=limit)

    def find_activity_logs_by_record_id(self, record_id: int) -> list[dict[str, Any]]:
        self._require_positive_int(record_id, "Record ID")
        return self._activity_log_dao.find_by_record_id(record_id)

    def find_activity_logs_by_date_range(
        self,
        start_date: datetime,
        end_date: datetime,
    ) -> list[dict[str, Any]]:
        return self._activity_log_dao.find_by_date_range(start_date, end_date)

    def get_activity_counts_by_operation(self) -> list[dict[str, Any]]:
        return self._activity_log_dao.count_by_operation_type()
