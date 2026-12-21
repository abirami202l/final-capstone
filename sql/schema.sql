-- ============================================================================
-- Gig Workforce and Freelance Talent Marketplace
-- Database Schema (T-SQL / Microsoft SQL Server, 3NF)
-- ============================================================================

IF DB_ID(N'GigMarketplaceDB') IS NULL
BEGIN
    CREATE DATABASE GigMarketplaceDB;
END
GO

USE GigMarketplaceDB;
GO

-- Drop views and tables in reverse dependency order for clean re-runs
IF OBJECT_ID(N'dbo.vw_top_freelancers', N'V') IS NOT NULL DROP VIEW dbo.vw_top_freelancers;
IF OBJECT_ID(N'dbo.vw_job_fill_rate', N'V') IS NOT NULL DROP VIEW dbo.vw_job_fill_rate;
IF OBJECT_ID(N'dbo.vw_skill_demand_supply', N'V') IS NOT NULL DROP VIEW dbo.vw_skill_demand_supply;
GO

IF OBJECT_ID(N'dbo.reviews', N'U') IS NOT NULL DROP TABLE dbo.reviews;
IF OBJECT_ID(N'dbo.contracts', N'U') IS NOT NULL DROP TABLE dbo.contracts;
IF OBJECT_ID(N'dbo.proposals', N'U') IS NOT NULL DROP TABLE dbo.proposals;
IF OBJECT_ID(N'dbo.job_skills', N'U') IS NOT NULL DROP TABLE dbo.job_skills;
IF OBJECT_ID(N'dbo.jobs', N'U') IS NOT NULL DROP TABLE dbo.jobs;
IF OBJECT_ID(N'dbo.freelancer_skills', N'U') IS NOT NULL DROP TABLE dbo.freelancer_skills;
IF OBJECT_ID(N'dbo.skills', N'U') IS NOT NULL DROP TABLE dbo.skills;
IF OBJECT_ID(N'dbo.freelancers', N'U') IS NOT NULL DROP TABLE dbo.freelancers;
IF OBJECT_ID(N'dbo.clients', N'U') IS NOT NULL DROP TABLE dbo.clients;
GO

-- 1. Clients
CREATE TABLE dbo.clients (
    client_id     INT IDENTITY(1,1) NOT NULL,
    full_name     NVARCHAR(100)     NOT NULL,
    email         NVARCHAR(150)     NOT NULL,
    company_name  NVARCHAR(150)     NULL,
    created_at    DATETIME2(0)      NOT NULL CONSTRAINT DF_clients_created_at DEFAULT SYSDATETIME(),
    CONSTRAINT PK_clients PRIMARY KEY (client_id),
    CONSTRAINT UQ_clients_email UNIQUE (email)
);
GO

-- 2. Freelancers
CREATE TABLE dbo.freelancers (
    freelancer_id     INT IDENTITY(1,1) NOT NULL,
    full_name         NVARCHAR(100)     NOT NULL,
    email             NVARCHAR(150)     NOT NULL,
    hourly_rate       DECIMAL(10, 2)    NOT NULL,
    lifetime_earnings DECIMAL(14, 2)    NOT NULL CONSTRAINT DF_freelancers_earnings DEFAULT (0.00),
    created_at        DATETIME2(0)      NOT NULL CONSTRAINT DF_freelancers_created_at DEFAULT SYSDATETIME(),
    CONSTRAINT PK_freelancers PRIMARY KEY (freelancer_id),
    CONSTRAINT UQ_freelancers_email UNIQUE (email),
    CONSTRAINT CK_freelancers_hourly_rate CHECK (hourly_rate > 0),
    CONSTRAINT CK_freelancers_earnings CHECK (lifetime_earnings >= 0)
);
GO

-- 3. Skills
CREATE TABLE dbo.skills (
    skill_id    INT IDENTITY(1,1) NOT NULL,
    skill_name  NVARCHAR(80)      NOT NULL,
    category    NVARCHAR(80)      NOT NULL,
    CONSTRAINT PK_skills PRIMARY KEY (skill_id),
    CONSTRAINT UQ_skills_name UNIQUE (skill_name)
);
GO

-- 4. Freelancer Skills (Many-to-Many Junction)
CREATE TABLE dbo.freelancer_skills (
    freelancer_id     INT          NOT NULL,
    skill_id          INT          NOT NULL,
    proficiency_level NVARCHAR(20) NOT NULL CONSTRAINT DF_fs_proficiency DEFAULT ('Intermediate'),
    CONSTRAINT PK_freelancer_skills PRIMARY KEY (freelancer_id, skill_id),
    CONSTRAINT FK_fs_freelancer FOREIGN KEY (freelancer_id) REFERENCES dbo.freelancers(freelancer_id) ON DELETE CASCADE,
    CONSTRAINT FK_fs_skill FOREIGN KEY (skill_id) REFERENCES dbo.skills(skill_id) ON DELETE CASCADE,
    CONSTRAINT CK_fs_proficiency CHECK (proficiency_level IN ('Beginner', 'Intermediate', 'Expert'))
);
GO

-- 5. Jobs
CREATE TABLE dbo.jobs (
    job_id       INT IDENTITY(1,1) NOT NULL,
    client_id    INT               NOT NULL,
    title        NVARCHAR(150)     NOT NULL,
    description  NVARCHAR(1000)    NOT NULL,
    budget       DECIMAL(12, 2)    NOT NULL,
    status       NVARCHAR(20)      NOT NULL CONSTRAINT DF_jobs_status DEFAULT ('Open'),
    created_at   DATETIME2(0)      NOT NULL CONSTRAINT DF_jobs_created_at DEFAULT SYSDATETIME(),
    CONSTRAINT PK_jobs PRIMARY KEY (job_id),
    CONSTRAINT FK_jobs_client FOREIGN KEY (client_id) REFERENCES dbo.clients(client_id),
    CONSTRAINT CK_jobs_budget CHECK (budget > 0),
    CONSTRAINT CK_jobs_status CHECK (status IN ('Open', 'In Progress', 'Completed', 'Cancelled'))
);
GO

-- 6. Job Skills (Many-to-Many Junction)
CREATE TABLE dbo.job_skills (
    job_id       INT NOT NULL,
    skill_id     INT NOT NULL,
    is_mandatory BIT NOT NULL CONSTRAINT DF_js_mandatory DEFAULT (1),
    CONSTRAINT PK_job_skills PRIMARY KEY (job_id, skill_id),
    CONSTRAINT FK_js_job FOREIGN KEY (job_id) REFERENCES dbo.jobs(job_id) ON DELETE CASCADE,
    CONSTRAINT FK_js_skill FOREIGN KEY (skill_id) REFERENCES dbo.skills(skill_id) ON DELETE CASCADE
);
GO

-- 7. Proposals (BR2: Unique per job & freelancer)
CREATE TABLE dbo.proposals (
    proposal_id       INT IDENTITY(1,1) NOT NULL,
    job_id            INT               NOT NULL,
    freelancer_id     INT               NOT NULL,
    bid_amount        DECIMAL(12, 2)    NOT NULL,
    cover_letter      NVARCHAR(1000)    NOT NULL,
    skill_match_score DECIMAL(5, 2)     NOT NULL CONSTRAINT DF_proposals_match DEFAULT (0.00),
    status            NVARCHAR(20)      NOT NULL CONSTRAINT DF_proposals_status DEFAULT ('Pending'),
    submitted_at      DATETIME2(0)      NOT NULL CONSTRAINT DF_proposals_submitted DEFAULT SYSDATETIME(),
    CONSTRAINT PK_proposals PRIMARY KEY (proposal_id),
    CONSTRAINT FK_proposals_job FOREIGN KEY (job_id) REFERENCES dbo.jobs(job_id),
    CONSTRAINT FK_proposals_freelancer FOREIGN KEY (freelancer_id) REFERENCES dbo.freelancers(freelancer_id),
    CONSTRAINT UQ_proposals_job_freelancer UNIQUE (job_id, freelancer_id),
    CONSTRAINT CK_proposals_bid CHECK (bid_amount > 0),
    CONSTRAINT CK_proposals_match CHECK (skill_match_score >= 0 AND skill_match_score <= 100),
    CONSTRAINT CK_proposals_status CHECK (status IN ('Pending', 'Accepted', 'Rejected', 'Withdrawn'))
);
GO

-- 8. Contracts (3NF: linked uniquely to proposal_id, which determines job & freelancer)
CREATE TABLE dbo.contracts (
    contract_id       INT IDENTITY(1,1) NOT NULL,
    proposal_id       INT               NOT NULL,
    agreed_amount     DECIMAL(12, 2)    NOT NULL,
    commission_rate   DECIMAL(5, 4)     NULL,
    commission_amount DECIMAL(12, 2)    NULL,
    freelancer_payout DECIMAL(12, 2)    NULL,
    status            NVARCHAR(20)      NOT NULL CONSTRAINT DF_contracts_status DEFAULT ('Offered'),
    payment_status    NVARCHAR(20)      NOT NULL CONSTRAINT DF_contracts_pay_status DEFAULT ('Unpaid'),
    created_at        DATETIME2(0)      NOT NULL CONSTRAINT DF_contracts_created DEFAULT SYSDATETIME(),
    completed_at      DATETIME2(0)      NULL,
    paid_at           DATETIME2(0)      NULL,
    CONSTRAINT PK_contracts PRIMARY KEY (contract_id),
    CONSTRAINT UQ_contracts_proposal UNIQUE (proposal_id),
    CONSTRAINT FK_contracts_proposal FOREIGN KEY (proposal_id) REFERENCES dbo.proposals(proposal_id),
    CONSTRAINT CK_contracts_amount CHECK (agreed_amount > 0),
    CONSTRAINT CK_contracts_comm_rate CHECK (commission_rate IS NULL OR (commission_rate >= 0 AND commission_rate <= 1)),
    CONSTRAINT CK_contracts_comm_amt CHECK (commission_amount IS NULL OR commission_amount >= 0),
    CONSTRAINT CK_contracts_payout CHECK (freelancer_payout IS NULL OR freelancer_payout >= 0),
    CONSTRAINT CK_contracts_status CHECK (status IN ('Offered', 'Active', 'Completed', 'Cancelled')),
    CONSTRAINT CK_contracts_pay_status CHECK (payment_status IN ('Unpaid', 'Paid', 'Refunded'))
);
GO

-- 9. Reviews (BR3: One review per completed contract)
CREATE TABLE dbo.reviews (
    review_id   INT IDENTITY(1,1) NOT NULL,
    contract_id INT               NOT NULL,
    rating      INT               NOT NULL,
    comment     NVARCHAR(1000)    NOT NULL,
    reviewed_at DATETIME2(0)      NOT NULL CONSTRAINT DF_reviews_at DEFAULT SYSDATETIME(),
    CONSTRAINT PK_reviews PRIMARY KEY (review_id),
    CONSTRAINT UQ_reviews_contract UNIQUE (contract_id),
    CONSTRAINT FK_reviews_contract FOREIGN KEY (contract_id) REFERENCES dbo.contracts(contract_id),
    CONSTRAINT CK_reviews_rating CHECK (rating BETWEEN 1 AND 5)
);
GO

-- ============================================================================
-- SQL Views Supporting Reports (R1-R3)
-- ============================================================================

-- R1 View: Top freelancers by earnings and rating
CREATE VIEW dbo.vw_top_freelancers AS
SELECT
    f.freelancer_id,
    f.full_name,
    f.email,
    f.hourly_rate,
    f.lifetime_earnings,
    COUNT(DISTINCT CASE WHEN c.status = 'Completed' THEN c.contract_id END) AS completed_contracts,
    COALESCE(SUM(CASE WHEN c.payment_status = 'Paid' THEN c.freelancer_payout ELSE 0 END), 0.00) AS total_net_payouts,
    CAST(AVG(CAST(r.rating AS DECIMAL(4, 2))) AS DECIMAL(4, 2)) AS average_rating,
    COUNT(DISTINCT r.review_id) AS review_count
FROM dbo.freelancers f
LEFT JOIN dbo.proposals p ON p.freelancer_id = f.freelancer_id
LEFT JOIN dbo.contracts c ON c.proposal_id = p.proposal_id
LEFT JOIN dbo.reviews r ON r.contract_id = c.contract_id
GROUP BY f.freelancer_id, f.full_name, f.email, f.hourly_rate, f.lifetime_earnings;
GO

-- R2 View: Job fill rate summary
CREATE VIEW dbo.vw_job_fill_rate AS
SELECT
    COUNT(*) AS total_jobs,
    SUM(CASE WHEN j.status = 'Open' THEN 1 ELSE 0 END) AS open_jobs,
    SUM(CASE WHEN j.status IN ('In Progress', 'Completed') THEN 1 ELSE 0 END) AS filled_jobs,
    SUM(CASE WHEN j.status = 'Completed' THEN 1 ELSE 0 END) AS completed_jobs,
    SUM(CASE WHEN j.status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled_jobs,
    CAST(
        CASE WHEN COUNT(*) = 0 THEN 0.00
             ELSE (SUM(CASE WHEN j.status IN ('In Progress', 'Completed') THEN 1 ELSE 0 END) * 100.0) / COUNT(*)
        END
    AS DECIMAL(5, 2)) AS fill_rate_percent
FROM dbo.jobs j;
GO

-- R3 View: Skill demand compared with skill supply
CREATE VIEW dbo.vw_skill_demand_supply AS
SELECT
    s.skill_id,
    s.skill_name,
    s.category,
    COUNT(DISTINCT js.job_id) AS demand_job_count,
    COUNT(DISTINCT fs.freelancer_id) AS supply_freelancer_count,
    COUNT(DISTINCT fs.freelancer_id) - COUNT(DISTINCT js.job_id) AS supply_surplus_or_gap
FROM dbo.skills s
LEFT JOIN dbo.job_skills js ON js.skill_id = s.skill_id
LEFT JOIN dbo.freelancer_skills fs ON fs.skill_id = s.skill_id
GROUP BY s.skill_id, s.skill_name, s.category;
GO
