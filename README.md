# Gig Workforce and Freelance Talent Marketplace (Python Track)

A layered, database-backed **console application** built in **Python 3.13** with **Microsoft SQL Server (T-SQL via `pyodbc`)** and **MongoDB (`pymongo`)**.

## Project Structure

```text
final capstone/
├── config.ini                  # SQL Server & MongoDB connection settings (no hardcoded credentials)
├── requirements.txt            # Python dependencies (pyodbc, pymongo)
├── .gitignore                  # Python cache and environment ignores
├── docs/
│   └── er_diagram.md           # 3NF Entity-Relationship diagram covering all 9 entities
├── sql/
│   ├── schema.sql              # T-SQL tables, constraints, and reporting views
│   ├── sample_data.sql         # Seed data (>=5 rows/master table, >=15 rows/transaction tables)
│   └── reports.sql             # Standalone T-SQL queries for reports R1-R3
├── entity/                     # Entity classes with _private attributes, defaults, @property getters/setters
├── exception/                  # Custom MarketplaceException hierarchy
├── util/                       # DBPropertyUtil, DBConnectionUtil (static), MongoConnectionUtil
├── dao/                        # IMarketplaceService (ABC), MarketplaceServiceImpl, ActivityLogDAO
├── main/                       # MainModule loop-driven console UI
└── tests/                      # 17 unit tests covering TC01-TC08, MongoDB, entities, and validation
```

## Implemented Requirements & Assumptions

### Functional Requirements (FR1–FR5) & Reports (R1–R3)
- **FR1**: Register clients, register freelancers, manage skills catalog, and assign freelancer skills with proficiency (`Beginner`, `Intermediate`, `Expert`).
- **FR2**: Post jobs with required skills (stored in `jobs` and `job_skills` inside a SQL transaction).
- **FR3**: Submit proposals with automatic `skill_match_score` calculation (`Decimal`), rank proposals by skill match & bid amount, and suggest top 5 freelancers for a job (Optional Extra).
- **FR4**: Accept a proposal inside a multi-table SQL transaction (`COMMIT`/`ROLLBACK`), transition contract lifecycle (`Offered -> Active -> Completed`, or `Offered/Active -> Cancelled`), and record payment with tiered commission.
- **FR5**: Record reviews for completed contracts.
- **R1–R3**: Top freelancers by earnings and rating (`vw_top_freelancers`), job fill rate (`vw_job_fill_rate`), and skill demand vs. supply (`vw_skill_demand_supply`).
- **MongoDB Activity Log**: Logs every successful business operation (`operation_name`, `related_record_id`, `performed_by`, `timestamp`, `details`) into `activity_log`, with console options to view recent logs, query by record ID, query by date range, and aggregate counts per operation type.

### Assumptions
1. **3NF Contract Relationship**: Each contract links uniquely to one accepted `proposal_id`, avoiding transitive duplication of `job_id`, `client_id`, and `freelancer_id`.
2. **Contract Lifecycle**: Accepting a proposal creates a contract in `Offered` status. A contract must move to `Active` before it can be completed and paid (`Completed` / `Paid`). `Offered` and `Active` contracts may be `Cancelled`.
3. **Tiered Commission Rates (BR4)**:
   - **Bronze** (`lifetime_earnings < 5000.00`): **15%** (`0.1500`)
   - **Silver** (`5000.00 <= lifetime_earnings < 20000.00`): **10%** (`0.1000`)
   - **Gold** (`lifetime_earnings >= 20000.00`): **5%** (`0.0500`)
   - On completion and payment, `freelancers.lifetime_earnings` increases by `freelancer_payout` (`agreed_amount - commission_amount`). All monetary values use `decimal.Decimal`.
4. **Skill Match Score**: Computed as `(matched_required_skills / total_required_skills) * 100`. If a job specifies zero required skills, the match score defaults to `100.00`.

## Setup Instructions

### 1. Install Python Dependencies
```powershell
pip install -r requirements.txt
```

### 2. Provision SQL Server Database (`GigMarketplaceDB`)
Run the T-SQL scripts in order using `sqlcmd` or SSMS:
```powershell
sqlcmd -S "localhost\SQLEXPRESS" -E -C -i sql\schema.sql
sqlcmd -S "localhost\SQLEXPRESS" -E -C -i sql\sample_data.sql
```
Optionally inspect reports directly:
```powershell
sqlcmd -S "localhost\SQLEXPRESS" -E -C -i sql\reports.sql
```

### 3. Configure `config.ini` & Start MongoDB
Update `[sqlserver]` and `[mongodb]` in `config.ini` to match your SQL Server instance/credentials and MongoDB URI (`mongodb://localhost:27017/` for local `mongod` or a MongoDB Atlas connection string).

## Running the Application & Tests

### Run the Console Application
```powershell
python -m main.main_module
```

### Run Unit Tests
```powershell
python -m unittest discover -s tests -v
```
All 17 unit tests run deterministically using an in-memory SQL/Mongo test double so they execute cleanly in any order without mutating live database rows.

## Demo Scenarios Walkthrough (Seeded Data)
- **Scenario A1 (BR1 & BR2)**:
  1. Choose option `6` and enter Job `14` to see pending proposals `#16` (Maya Lin) and `#17` (Ethan Brooks).
  2. Choose option `5` to submit a second proposal for Job `14` from Freelancer `2` (Maya Lin) -> refused with `DuplicateProposalException`.
  3. Choose option `8` and accept Proposal `16` -> creates Contract and automatically rejects Proposal `17`.
- **Scenario A2 (BR4 & BR3)**:
  1. Choose option `10` for Contract `11` (`Active`, not completed) -> refused with `ReviewNotAllowedException`.
  2. Choose option `9` -> `2` (Complete & Pay) on Contract `11` (Neha Verma, Silver tier `9400.00`) -> computes 10% commission (`310.00`) and net payout (`2790.00`).
  3. Choose option `10` for Contract `11` -> review succeeds; a second review for Contract `11` is refused.

## Sample Verified Output
```text
--- R1: Top Freelancers by Earnings & Rating ---
  #1 Rohan Sharma | Lifetime: 24500.00 | Completed: 2 | Avg Rating: 4.50 (2 reviews)
  #3 Liam OConnor | Lifetime: 21200.00 | Completed: 1 | Avg Rating: 5.00 (1 reviews)
  #8 Zara Al-Mansoor | Lifetime: 18500.00 | Completed: 1 | Avg Rating: 5.00 (1 reviews)
...
Ran 17 tests in 0.06s - OK
```

## AI Assistant Disclosure
An AI coding assistant was used to help scaffold the layered project structure, T-SQL scripts, unit tests, and documentation. All code, SQL queries, business rules, and tests have been structured cleanly for full explanation and demo walkthrough.
