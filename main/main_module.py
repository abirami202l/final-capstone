"""Menu-driven console application for Gig Workforce and Freelance Talent Marketplace."""

from datetime import datetime, time, timezone
from decimal import Decimal, InvalidOperation

from dao.marketplace_service import IMarketplaceService
from dao.marketplace_service_impl import MarketplaceServiceImpl
from entity.client import Client
from entity.freelancer import Freelancer
from entity.job import Job
from entity.proposal import Proposal
from entity.review import Review
from entity.skill import Skill
from exception.marketplace_exceptions import InvalidInputException, MarketplaceException
from util.db_connection_util import DBConnectionUtil
from util.mongo_connection_util import MongoConnectionUtil


class MainModule:
    """Console entry point providing menu options for FR1-FR5, R1-R3, and MongoDB logs."""

    def __init__(self, service: IMarketplaceService | None = None) -> None:
        self._service = service or MarketplaceServiceImpl()

    # ------------------------------------------------------------------
    # Input Validation Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _prompt_non_empty(label: str) -> str:
        value = input(f"{label}: ").strip()
        if not value:
            raise InvalidInputException(f"{label} cannot be empty.")
        return value

    @staticmethod
    def _prompt_int(label: str) -> int:
        raw = input(f"{label}: ").strip()
        if not raw:
            raise InvalidInputException(f"{label} cannot be empty.")
        try:
            value = int(raw)
        except ValueError as exc:
            raise InvalidInputException(f"{label} must be a valid integer.") from exc
        if value <= 0:
            raise InvalidInputException(f"{label} must be greater than 0.")
        return value

    @staticmethod
    def _prompt_decimal(label: str) -> Decimal:
        raw = input(f"{label}: ").strip()
        if not raw:
            raise InvalidInputException(f"{label} cannot be empty.")
        try:
            value = Decimal(raw)
        except InvalidOperation as exc:
            raise InvalidInputException(f"{label} must be a valid decimal number.") from exc
        if value <= Decimal("0.00"):
            raise InvalidInputException(f"{label} must be greater than 0.")
        return value

    @staticmethod
    def _prompt_int_list(label: str) -> list[int]:
        raw = input(f"{label} (comma-separated, or blank for none): ").strip()
        if not raw:
            return []
        result: list[int] = []
        for token in raw.split(","):
            part = token.strip()
            if not part:
                continue
            try:
                val = int(part)
            except ValueError as exc:
                raise InvalidInputException(f"Invalid ID '{part}' in {label}.") from exc
            if val <= 0:
                raise InvalidInputException(f"IDs in {label} must be positive integers.")
            result.append(val)
        return result

    @staticmethod
    def _prompt_date(label: str) -> datetime:
        raw = input(f"{label} (YYYY-MM-DD): ").strip()
        if not raw:
            raise InvalidInputException(f"{label} cannot be empty.")
        try:
            parsed = datetime.strptime(raw, "%Y-%m-%d")
        except ValueError as exc:
            raise InvalidInputException(f"{label} must follow YYYY-MM-DD format.") from exc
        return parsed.replace(tzinfo=timezone.utc)

    # ------------------------------------------------------------------
    # Menu Action Handlers
    # ------------------------------------------------------------------
    def _handle_register_client(self) -> None:
        full_name = self._prompt_non_empty("Client full name")
        email = self._prompt_non_empty("Client email")
        company = input("Company name (optional): ").strip() or None
        created = self._service.register_client(
            Client(full_name=full_name, email=email, company_name=company)
        )
        print(f"[SUCCESS] Registered {created}")

    def _handle_register_freelancer(self) -> None:
        full_name = self._prompt_non_empty("Freelancer full name")
        email = self._prompt_non_empty("Freelancer email")
        hourly_rate = self._prompt_decimal("Hourly rate")
        created = self._service.register_freelancer(
            Freelancer(full_name=full_name, email=email, hourly_rate=hourly_rate)
        )
        print(f"[SUCCESS] Registered {created}")

        skills = self._service.list_skills()
        if skills:
            print("Available skills:", ", ".join(f"{s.skill_id}:{s.skill_name}" for s in skills))
            skill_ids = self._prompt_int_list("Assign Skill IDs")
            for sid in skill_ids:
                prof = input(f"Proficiency for skill {sid} (Beginner/Intermediate/Expert) [Intermediate]: ").strip() or "Intermediate"
                self._service.assign_skill_to_freelancer(created.freelancer_id, sid, prof)
            if skill_ids:
                print(f"[SUCCESS] Assigned {len(skill_ids)} skill(s) to freelancer {created.freelancer_id}.")

    def _handle_skills_menu(self) -> None:
        print("1. Add new skill to catalog")
        print("2. Assign skill to existing freelancer")
        print("3. View freelancer skills")
        choice = self._prompt_non_empty("Select sub-option")
        if choice == "1":
            name = self._prompt_non_empty("Skill name")
            category = self._prompt_non_empty("Category")
            skill = self._service.add_skill(Skill(skill_name=name, category=category))
            print(f"[SUCCESS] Added {skill}")
        elif choice == "2":
            fid = self._prompt_int("Freelancer ID")
            skills = self._service.list_skills()
            print("Skills:", ", ".join(f"{s.skill_id}:{s.skill_name}" for s in skills))
            sid = self._prompt_int("Skill ID")
            prof = input("Proficiency (Beginner/Intermediate/Expert) [Intermediate]: ").strip() or "Intermediate"
            fs = self._service.assign_skill_to_freelancer(fid, sid, prof)
            print(f"[SUCCESS] Saved {fs}")
        elif choice == "3":
            fid = self._prompt_int("Freelancer ID")
            rows = self._service.get_freelancer_skills(fid)
            if not rows:
                print("No skills recorded for this freelancer.")
                return
            for r in rows:
                print(f"  - [{r['skill_id']}] {r['skill_name']} ({r['category']}) — {r['proficiency_level']}")
        else:
            raise InvalidInputException("Invalid sub-option.")

    def _handle_post_job(self) -> None:
        client_id = self._prompt_int("Client ID")
        title = self._prompt_non_empty("Job title")
        description = self._prompt_non_empty("Job description")
        budget = self._prompt_decimal("Budget")
        skills = self._service.list_skills()
        if skills:
            print("Available skills:", ", ".join(f"{s.skill_id}:{s.skill_name}" for s in skills))
        skill_ids = self._prompt_int_list("Required Skill IDs")
        job = self._service.post_job(
            Job(client_id=client_id, title=title, description=description, budget=budget),
            required_skill_ids=skill_ids,
        )
        print(f"[SUCCESS] Posted {job}")

    def _handle_submit_proposal(self) -> None:
        job_id = self._prompt_int("Job ID")
        freelancer_id = self._prompt_int("Freelancer ID")
        bid_amount = self._prompt_decimal("Bid amount")
        cover_letter = self._prompt_non_empty("Cover letter")
        proposal = self._service.submit_proposal(
            Proposal(
                job_id=job_id,
                freelancer_id=freelancer_id,
                bid_amount=bid_amount,
                cover_letter=cover_letter,
            )
        )
        print(
            f"[SUCCESS] Proposal #{proposal.proposal_id} submitted | "
            f"Skill Match: {proposal.skill_match_score}% | Bid: {proposal.bid_amount}"
        )

    def _handle_ranked_proposals(self) -> None:
        job_id = self._prompt_int("Job ID")
        proposals = self._service.list_proposals_for_job_ranked(job_id)
        if not proposals:
            print(f"No proposals found for Job {job_id}.")
            return
        print(f"\n--- Ranked Proposals for Job {job_id} ---")
        for p in proposals:
            print(
                f"  Proposal #{p['proposal_id']} | Freelancer #{p['freelancer_id']} ({p['freelancer_name']}) | "
                f"Match: {p['skill_match_score']}% | Bid: {p['bid_amount']} | Status: {p['status']}"
            )

    def _handle_suggest_top_freelancers(self) -> None:
        job_id = self._prompt_int("Job ID")
        suggestions = self._service.suggest_top_freelancers_for_job(job_id, limit=5)
        if not suggestions:
            print("No freelancers available.")
            return
        print(f"\n--- Top 5 Suggested Freelancers for Job {job_id} ---")
        for idx, f in enumerate(suggestions, start=1):
            print(
                f"  {idx}. {f['full_name']} (ID {f['freelancer_id']}) | "
                f"Match: {f['skill_match_score']}% ({f['matched_skills']}/{f['required_skills']}) | "
                f"Avg Rating: {f['avg_rating']} | Rate: {f['hourly_rate']}/hr"
            )

    def _handle_accept_proposal(self) -> None:
        proposal_id = self._prompt_int("Proposal ID to accept")
        contract = self._service.accept_proposal(proposal_id)
        print(
            f"[SUCCESS] Proposal accepted! Created Contract #{contract.contract_id} "
            f"(Status: {contract.status}, Agreed Amount: {contract.agreed_amount})."
        )

    def _handle_contract_lifecycle(self) -> None:
        print("1. Activate Offered Contract (Offered -> Active)")
        print("2. Complete & Pay Active Contract (Active -> Completed, tiered commission)")
        print("3. Cancel Contract (Offered/Active -> Cancelled)")
        choice = self._prompt_non_empty("Select lifecycle action")
        contract_id = self._prompt_int("Contract ID")
        if choice == "1":
            contract = self._service.activate_contract(contract_id)
            print(f"[SUCCESS] Contract #{contract.contract_id} is now '{contract.status}'.")
        elif choice == "2":
            contract = self._service.complete_and_pay_contract(contract_id)
            rate_pct = (contract.commission_rate or Decimal("0")) * Decimal("100")
            print(
                f"[SUCCESS] Contract #{contract.contract_id} Completed & Paid!\n"
                f"  Agreed Amount : {contract.agreed_amount}\n"
                f"  Commission    : {contract.commission_amount} ({rate_pct:.2f}%)\n"
                f"  Net Payout    : {contract.freelancer_payout}"
            )
        elif choice == "3":
            contract = self._service.cancel_contract(contract_id)
            print(f"[SUCCESS] Contract #{contract.contract_id} has been Cancelled.")
        else:
            raise InvalidInputException("Invalid lifecycle option.")

    def _handle_add_review(self) -> None:
        contract_id = self._prompt_int("Completed Contract ID")
        rating = self._prompt_int("Rating (1-5)")
        comment = self._prompt_non_empty("Review comment")
        review = self._service.add_review(
            Review(contract_id=contract_id, rating=rating, comment=comment)
        )
        print(f"[SUCCESS] Recorded {review}")

    def _handle_reports(self) -> None:
        print("1. R1: Top Freelancers by Earnings and Rating")
        print("2. R2: Job Fill Rate")
        print("3. R3: Skill Demand vs Skill Supply")
        choice = self._prompt_non_empty("Select report")
        if choice == "1":
            rows = self._service.get_top_freelancers_report()
            print("\n--- R1: Top Freelancers by Earnings & Rating ---")
            for r in rows:
                print(
                    f"  #{r['freelancer_id']} {r['full_name']} | Lifetime: {r['lifetime_earnings']} | "
                    f"Completed: {r['completed_contracts']} | Avg Rating: {r['average_rating']} ({r['review_count']} reviews)"
                )
        elif choice == "2":
            report = self._service.get_job_fill_rate_report()
            s = report["summary"]
            print("\n--- R2: Job Fill Rate Summary ---")
            print(
                f"  Total: {s['total_jobs']} | Open: {s['open_jobs']} | "
                f"Filled: {s['filled_jobs']} (Completed: {s['completed_jobs']}) | "
                f"Cancelled: {s['cancelled_jobs']} | Fill Rate: {s['fill_rate_percent']}%"
            )
            print("  By Client:")
            for c in report["by_client"]:
                print(
                    f"    Client #{c['client_id']} {c['client_name']} ({c['company_name'] or '-'}): "
                    f"{c['filled_jobs']}/{c['total_jobs']} ({c['fill_rate_percent']}%)"
                )
        elif choice == "3":
            rows = self._service.get_skill_demand_supply_report()
            print("\n--- R3: Skill Demand vs Skill Supply ---")
            for r in rows:
                print(
                    f"  {r['skill_name']} ({r['category']}): "
                    f"Demand={r['demand_job_count']} jobs | Supply={r['supply_freelancer_count']} freelancers | "
                    f"Balance={r['supply_surplus_or_gap']}"
                )
        else:
            raise InvalidInputException("Invalid report option.")

    def _handle_browse(self) -> None:
        print("1. List Clients")
        print("2. List Freelancers")
        print("3. List Jobs")
        print("4. List Contracts")
        print("5. List Reviews for Freelancer")
        choice = self._prompt_non_empty("Select view")
        if choice == "1":
            for c in self._service.list_clients():
                print(f"  [{c.client_id}] {c.full_name} <{c.email}> ({c.company_name or '-'})")
        elif choice == "2":
            for f in self._service.list_freelancers():
                print(
                    f"  [{f.freelancer_id}] {f.full_name} <{f.email}> | "
                    f"Rate: {f.hourly_rate}/hr | Lifetime: {f.lifetime_earnings}"
                )
        elif choice == "3":
            status = input("Filter by status (Open/In Progress/Completed/Cancelled, or blank for all): ").strip() or None
            for j in self._service.list_jobs(status=status):
                print(f"  [{j.job_id}] {j.title} (Client #{j.client_id}) | Budget: {j.budget} | {j.status}")
        elif choice == "4":
            status = input("Filter by status (Offered/Active/Completed/Cancelled, or blank for all): ").strip() or None
            for ct in self._service.list_contracts(status=status):
                print(
                    f"  [{ct.contract_id}] Proposal #{ct.proposal_id} | Amount: {ct.agreed_amount} | "
                    f"Status: {ct.status} | Payment: {ct.payment_status} | Payout: {ct.freelancer_payout or '-'}"
                )
        elif choice == "5":
            fid = self._prompt_int("Freelancer ID")
            reviews = self._service.list_reviews_for_freelancer(fid)
            if not reviews:
                print("No reviews found for this freelancer.")
                return
            for rv in reviews:
                print(
                    f"  Review #{rv['review_id']} | Contract #{rv['contract_id']} ({rv['job_title']}) | "
                    f"Rating: {rv['rating']}/5 | {rv['comment']}"
                )
        else:
            raise InvalidInputException("Invalid browse option.")

    def _handle_activity_logs(self) -> None:
        print("1. Show Recent Activity Logs & Operation Counts")
        print("2. Find Activity Logs by Record ID")
        print("3. Find Activity Logs by Date Range")
        choice = self._prompt_non_empty("Select log option")

        if choice == "1":
            counts = self._service.get_activity_counts_by_operation()
            print("\n--- Activity Counts by Operation Type ---")
            if not counts:
                print("  No activity records logged yet.")
            for row in counts:
                print(f"  {row['operation_name']}: {row['count']}")

            logs = self._service.get_recent_activity_logs(limit=15)
            print("\n--- Recent Activity Logs ---")
            for doc in logs:
                print(
                    f"  [{doc.get('timestamp')}] {doc.get('operation_name')} | "
                    f"Record ID: {doc.get('related_record_id')} | By: {doc.get('performed_by')} | "
                    f"Details: {doc.get('details')}"
                )
        elif choice == "2":
            record_id = self._prompt_int("Related Record ID")
            logs = self._service.find_activity_logs_by_record_id(record_id)
            if not logs:
                print(f"No activity logs found for record ID {record_id}.")
                return
            for doc in logs:
                print(
                    f"  [{doc.get('timestamp')}] {doc.get('operation_name')} | "
                    f"By: {doc.get('performed_by')} | Details: {doc.get('details')}"
                )
        elif choice == "3":
            start_dt = self._prompt_date("Start date")
            end_raw = self._prompt_date("End date")
            end_dt = datetime.combine(end_raw.date(), time(23, 59, 59), tzinfo=timezone.utc)
            logs = self._service.find_activity_logs_by_date_range(start_dt, end_dt)
            if not logs:
                print("No activity logs found in that date range.")
                return
            for doc in logs:
                print(
                    f"  [{doc.get('timestamp')}] {doc.get('operation_name')} | "
                    f"Record ID: {doc.get('related_record_id')} | By: {doc.get('performed_by')}"
                )
        else:
            raise InvalidInputException("Invalid log option.")

    # ------------------------------------------------------------------
    # Main Loop
    # ------------------------------------------------------------------
    @staticmethod
    def _print_menu() -> None:
        print("\n============================================================")
        print("   GIG WORKFORCE & FREELANCE TALENT MARKETPLACE (PYTHON)")
        print("============================================================")
        print("  1.  Register Client (FR1)")
        print("  2.  Register Freelancer & Assign Skills (FR1)")
        print("  3.  Manage Skills & Freelancer Skills (FR1)")
        print("  4.  Post Job with Required Skills (FR2)")
        print("  5.  Submit Proposal (FR3 / BR2)")
        print("  6.  View Ranked Proposals for a Job (FR3)")
        print("  7.  Suggest Best 5 Freelancers for a Job (Extra)")
        print("  8.  Accept Proposal -> Create Contract (FR4 / BR1)")
        print("  9.  Contract Lifecycle & Payment w/ Commission (FR4 / BR4)")
        print("  10. Add Review for Completed Contract (FR5 / BR3)")
        print("  11. View Reports (R1, R2, R3)")
        print("  12. Browse Records (Clients, Freelancers, Jobs, Contracts)")
        print("  13. View MongoDB Activity Log & Operation Counts")
        print("  0.  Exit")
        print("============================================================")

    def run(self) -> None:
        """Run the interactive console loop without crashing on invalid inputs or rule errors."""
        handlers = {
            "1": self._handle_register_client,
            "2": self._handle_register_freelancer,
            "3": self._handle_skills_menu,
            "4": self._handle_post_job,
            "5": self._handle_submit_proposal,
            "6": self._handle_ranked_proposals,
            "7": self._handle_suggest_top_freelancers,
            "8": self._handle_accept_proposal,
            "9": self._handle_contract_lifecycle,
            "10": self._handle_add_review,
            "11": self._handle_reports,
            "12": self._handle_browse,
            "13": self._handle_activity_logs,
        }

        try:
            while True:
                self._print_menu()
                try:
                    choice = input("Enter choice: ").strip()
                except EOFError:
                    print("\nInput stream closed. Exiting.")
                    break

                if choice == "0":
                    print("Goodbye!")
                    break

                handler = handlers.get(choice)
                if handler is None:
                    print("[ERROR] Invalid menu option. Please enter a number between 0 and 13.")
                    continue

                try:
                    handler()
                except MarketplaceException as exc:
                    print(f"[BUSINESS/VALIDATION ERROR] {exc}")
                except Exception as exc:
                    print(f"[UNEXPECTED ERROR] {exc}")
        except KeyboardInterrupt:
            print("\nInterrupted by user. Exiting cleanly.")
        finally:
            MarketplaceServiceImpl.close_connections()
            MongoConnectionUtil.close_client()

    @staticmethod
    def main() -> None:
        """Entry point method as specified in Section 4.7."""
        app = MainModule()
        app.run()


if __name__ == "__main__":
    MainModule.main()
