# Entity-Relationship Diagram (3NF)

The database schema `GigMarketplaceDB` models all **9 required entities** in **Third Normal Form (3NF)** using T-SQL (Microsoft SQL Server), plus the Python-track MongoDB `activity_log` collection.

![Gig Workforce Marketplace ER Diagram](er_diagram.svg)

```mermaid
erDiagram
    CLIENTS ||--o{ JOBS : "posts"
    JOBS ||--o{ JOB_SKILLS : "requires"
    SKILLS ||--o{ JOB_SKILLS : "tagged_in"
    FREELANCERS ||--o{ FREELANCER_SKILLS : "possesses"
    SKILLS ||--o{ FREELANCER_SKILLS : "assigned_to"
    JOBS ||--o{ PROPOSALS : "receives"
    FREELANCERS ||--o{ PROPOSALS : "submits"
    PROPOSALS ||--o| CONTRACTS : "becomes"
    CONTRACTS ||--o| REVIEWS : "receives"

    CLIENTS {
        int client_id PK
        nvarchar full_name
        nvarchar email UK
        nvarchar company_name
        datetime2 created_at
    }
    FREELANCERS {
        int freelancer_id PK
        nvarchar full_name
        nvarchar email UK
        decimal hourly_rate
        decimal lifetime_earnings
        datetime2 created_at
    }
    SKILLS {
        int skill_id PK
        nvarchar skill_name UK
        nvarchar category
    }
    FREELANCER_SKILLS {
        int freelancer_id PK,FK
        int skill_id PK,FK
        nvarchar proficiency_level
    }
    JOBS {
        int job_id PK
        int client_id FK
        nvarchar title
        nvarchar description
        decimal budget
        nvarchar status
        datetime2 created_at
    }
    JOB_SKILLS {
        int job_id PK,FK
        int skill_id PK,FK
        bit is_mandatory
    }
    PROPOSALS {
        int proposal_id PK
        int job_id FK
        int freelancer_id FK
        decimal bid_amount
        nvarchar cover_letter
        decimal skill_match_score
        nvarchar status
        datetime2 submitted_at
    }
    CONTRACTS {
        int contract_id PK
        int proposal_id UK,FK
        decimal agreed_amount
        decimal commission_rate
        decimal commission_amount
        decimal freelancer_payout
        nvarchar status
        nvarchar payment_status
        datetime2 created_at
        datetime2 completed_at
        datetime2 paid_at
    }
    REVIEWS {
        int review_id PK
        int contract_id UK,FK
        int rating
        nvarchar comment
        datetime2 reviewed_at
    }
```

## Normalisation Notes (3NF)
- **1NF**: All columns hold atomic values; junction tables `freelancer_skills` and `job_skills` eliminate multi-valued skill lists.
- **2NF**: Every non-key attribute in composite-key tables (`freelancer_skills`, `job_skills`) depends on the full composite primary key `(freelancer_id, skill_id)` and `(job_id, skill_id)`.
- **3NF**: `contracts` references `proposal_id` (`UNIQUE`), avoiding transitive duplication of `job_id`, `client_id`, and `freelancer_id` (which are derived via `proposals` -> `jobs` -> `clients`).
- **Constraints**:
  - `UNIQUE (job_id, freelancer_id)` on `proposals` enforces **BR2** (one proposal per freelancer per job).
  - `UNIQUE (contract_id)` on `reviews` enforces **BR3** (one review per completed contract).
  - `CHECK` constraints enforce positive monetary amounts, valid statuses, and ratings `1..5`.
