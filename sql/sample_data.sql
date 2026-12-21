-- ============================================================================
-- Gig Workforce and Freelance Talent Marketplace
-- Sample Data Script (T-SQL / Microsoft SQL Server)
-- Master tables: >= 5 rows each; Transaction tables (proposals & contracts): >= 15 rows
-- ============================================================================

USE GigMarketplaceDB;
GO

-- Clear existing data in reverse FK order
DELETE FROM dbo.reviews;
DELETE FROM dbo.contracts;
DELETE FROM dbo.proposals;
DELETE FROM dbo.job_skills;
DELETE FROM dbo.jobs;
DELETE FROM dbo.freelancer_skills;
DELETE FROM dbo.skills;
DELETE FROM dbo.freelancers;
DELETE FROM dbo.clients;
GO

IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID('dbo.clients') AND last_value IS NOT NULL)
    DBCC CHECKIDENT ('dbo.clients', RESEED, 0);
IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID('dbo.freelancers') AND last_value IS NOT NULL)
    DBCC CHECKIDENT ('dbo.freelancers', RESEED, 0);
IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID('dbo.skills') AND last_value IS NOT NULL)
    DBCC CHECKIDENT ('dbo.skills', RESEED, 0);
IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID('dbo.jobs') AND last_value IS NOT NULL)
    DBCC CHECKIDENT ('dbo.jobs', RESEED, 0);
IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID('dbo.proposals') AND last_value IS NOT NULL)
    DBCC CHECKIDENT ('dbo.proposals', RESEED, 0);
IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID('dbo.contracts') AND last_value IS NOT NULL)
    DBCC CHECKIDENT ('dbo.contracts', RESEED, 0);
IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID('dbo.reviews') AND last_value IS NOT NULL)
    DBCC CHECKIDENT ('dbo.reviews', RESEED, 0);
GO

-- 1. Clients (6 rows)
INSERT INTO dbo.clients (full_name, email, company_name) VALUES
(N'Aarav Mehta',    N'aarav.mehta@finpulse.io',      N'FinPulse Technologies'),
(N'Sophia Turner',  N'sophia.turner@cloudcart.com',  N'CloudCart Retail'),
(N'Vikram Nair',    N'vikram.nair@medibridge.org',   N'MediBridge Health'),
(N'Elena Rostova',  N'elena.rostova@nordicdata.eu',  N'NordicData Analytics'),
(N'Marcus Vance',   N'marcus.vance@eduspark.co',     N'EduSpark Learning'),
(N'Priya Kapoor',   N'priya.kapoor@greengrid.in',    N'GreenGrid Energy');
GO

-- 2. Freelancers (8 rows, covering Bronze < 5000, Silver 5000-19999.99, Gold >= 20000 tiers)
INSERT INTO dbo.freelancers (full_name, email, hourly_rate, lifetime_earnings) VALUES
(N'Rohan Sharma',   N'rohan.sharma@devmail.com',     65.00, 24500.00), -- Gold tier (5%)
(N'Maya Lin',       N'maya.lin@designhub.io',        55.00, 12800.00), -- Silver tier (10%)
(N'Liam OConnor',   N'liam.oconnor@cloudops.net',    75.00, 21200.00), -- Gold tier (5%)
(N'Ananya Iyer',    N'ananya.iyer@pycraft.dev',      50.00,  7600.00), -- Silver tier (10%)
(N'Carlos Mendez',  N'carlos.mendez@sqlworks.org',   45.00,  3200.00), -- Bronze tier (15%)
(N'Neha Verma',     N'neha.verma@mlstudio.ai',       70.00,  9400.00), -- Silver tier (10%)
(N'Ethan Brooks',   N'ethan.brooks@webcraft.co',     40.00,  1500.00), -- Bronze tier (15%)
(N'Zara Al-Mansoor',N'zara.mansoor@secops.io',       80.00, 18500.00); -- Silver tier (10%)
GO

-- 3. Skills (10 rows)
INSERT INTO dbo.skills (skill_name, category) VALUES
(N'Python',          N'Backend'),
(N'SQL Server',      N'Database'),
(N'MongoDB',         N'Database'),
(N'React',           N'Frontend'),
(N'TypeScript',      N'Frontend'),
(N'Azure',           N'Cloud'),
(N'Docker',          N'DevOps'),
(N'Machine Learning',N'Data Science'),
(N'REST APIs',       N'Backend'),
(N'Cybersecurity',   N'Security');
GO

-- 4. Freelancer Skills
INSERT INTO dbo.freelancer_skills (freelancer_id, skill_id, proficiency_level) VALUES
(1, 1, N'Expert'), (1, 2, N'Expert'), (1, 3, N'Intermediate'), (1, 9, N'Expert'),
(2, 4, N'Expert'), (2, 5, N'Expert'), (2, 9, N'Intermediate'),
(3, 6, N'Expert'), (3, 7, N'Expert'), (3, 1, N'Intermediate'), (3, 10, N'Intermediate'),
(4, 1, N'Expert'), (4, 2, N'Intermediate'), (4, 3, N'Expert'), (4, 9, N'Expert'),
(5, 2, N'Expert'), (5, 1, N'Intermediate'), (5, 3, N'Beginner'),
(6, 1, N'Expert'), (6, 8, N'Expert'), (6, 2, N'Intermediate'),
(7, 4, N'Intermediate'), (7, 5, N'Intermediate'), (7, 9, N'Beginner'),
(8, 10, N'Expert'), (8, 6, N'Intermediate'), (8, 7, N'Intermediate');
GO

-- 5. Jobs (16 rows so contracts/proposals span plenty of realistic history)
INSERT INTO dbo.jobs (client_id, title, description, budget, status) VALUES
(1, N'Payment Ledger Migration',         N'Migrate legacy ledger to SQL Server with audit log.',      3000.00, N'Completed'),
(2, N'Storefront Checkout UI',           N'Build responsive React + TypeScript checkout flow.',      2200.00, N'Completed'),
(3, N'Patient Telemetry Pipeline',       N'Ingest HL7 telemetry into MongoDB and SQL Server.',     4000.00, N'Completed'),
(4, N'Churn Prediction Model',           N'Train Python ML model for B2B customer churn.',         3500.00, N'Completed'),
(5, N'Azure Container Deployment',       N'Dockerize and deploy microservice stack to Azure.',     2800.00, N'Completed'),
(6, N'Grid Security Audit',              N'Perform penetration testing and Azure security hardening.',4500.00, N'Completed'),
(1, N'API Gateway Rate Limiter',         N'Implement Python REST API gateway with Redis/Mongo.',   2500.00, N'Completed'),
(2, N'Inventory Sync Service',           N'Sync warehouse inventory across SQL Server & MongoDB.',   2700.00, N'Completed'),
(3, N'Appointment Booking Portal',       N'React & TypeScript patient scheduling frontend.',       2400.00, N'Completed'),
(4, N'Data Warehouse Tuning',            N'Optimize T-SQL stored procedures and indexing.',        1800.00, N'Completed'),
(5, N'Course Recommendation Engine',     N'Build ML recommendation API in Python.',                3200.00, N'In Progress'),
(6, N'Zero-Trust Network Setup',         N'Configure Azure RBAC and container policies.',          3800.00, N'In Progress'),
(1, N'Fraud Scoring Microservice',       N'Python + MongoDB real-time fraud scoring service.',     3600.00, N'In Progress'),
(2, N'Analytics Dashboard Refresh',      N'Modernize React charts and TypeScript types.',          2100.00, N'Open'),
(3, N'FHIR REST Adapter',                N'Build Python REST API adapter for FHIR endpoints.',     2900.00, N'Open'),
(4, N'SQL & MongoDB ETL Bridge',         N'Stream SQL Server changes into MongoDB.',               2600.00, N'Cancelled');
GO

-- 6. Job Skills
INSERT INTO dbo.job_skills (job_id, skill_id, is_mandatory) VALUES
(1, 1, 1), (1, 2, 1), (1, 3, 0),
(2, 4, 1), (2, 5, 1),
(3, 1, 1), (3, 2, 1), (3, 3, 1),
(4, 1, 1), (4, 8, 1), (4, 2, 0),
(5, 6, 1), (5, 7, 1),
(6, 10, 1), (6, 6, 1),
(7, 1, 1), (7, 9, 1), (7, 3, 0),
(8, 1, 1), (8, 2, 1), (8, 3, 1),
(9, 4, 1), (9, 5, 1), (9, 9, 0),
(10, 2, 1),
(11, 1, 1), (11, 8, 1), (11, 9, 1),
(12, 10, 1), (12, 6, 1), (12, 7, 1),
(13, 1, 1), (13, 3, 1), (13, 9, 1),
(14, 4, 1), (14, 5, 1),
(15, 1, 1), (15, 9, 1), (15, 2, 0),
(16, 1, 1), (16, 2, 1), (16, 3, 1);
GO

-- 7. Proposals (22 rows >= 15)
INSERT INTO dbo.proposals (job_id, freelancer_id, bid_amount, cover_letter, skill_match_score, status) VALUES
(1,  1, 2800.00, N'Experienced with Python and T-SQL financial ledgers.',        100.00, N'Accepted'),
(1,  5, 2600.00, N'Can deliver SQL Server migration and audit scripts.',         100.00, N'Rejected'),
(2,  2, 2100.00, N'Built 10+ React/TS e-commerce checkouts.',                    100.00, N'Accepted'),
(2,  7, 1950.00, N'Available immediately for frontend checkout work.',           100.00, N'Rejected'),
(3,  4, 3800.00, N'Python + SQL Server + MongoDB telemetry expert.',             100.00, N'Accepted'),
(4,  6, 3400.00, N'Built production churn models in Python.',                    100.00, N'Accepted'),
(5,  3, 2700.00, N'Azure & Docker certified architect.',                         100.00, N'Accepted'),
(6,  8, 4200.00, N'Enterprise security audits and Azure hardening.',             100.00, N'Accepted'),
(7,  1, 2400.00, N'High-throughput Python REST APIs with Mongo logging.',        100.00, N'Accepted'),
(8,  4, 2600.00, N'Reliable dual-DB sync pipelines.',                            100.00, N'Accepted'),
(9,  2, 2300.00, N'Clean accessible React booking UX.',                          100.00, N'Accepted'),
(10, 5, 1700.00, N'Deep T-SQL query plan and index tuning.',                     100.00, N'Accepted'),
(11, 6, 3100.00, N'ML recommender using Python.',                                 66.67, N'Accepted'),
(12, 8, 3600.00, N'Zero-trust Azure and container hardening.',                   100.00, N'Accepted'),
(13, 1, 3500.00, N'Real-time fraud scoring APIs in Python.',                     100.00, N'Accepted'),
(14, 2, 2000.00, N'Ready to refresh React dashboard components.',                100.00, N'Pending'),
(14, 7, 1850.00, N'Competitive rate for React + TypeScript.',                    100.00, N'Pending'),
(15, 1, 2850.00, N'Healthcare REST APIs in Python & SQL Server.',                100.00, N'Pending'),
(15, 4, 2750.00, N'REST APIs + SQL Server integration experience.',              100.00, N'Pending'),
(15, 5, 2500.00, N'Strong SQL Server & Python backend skills.',                  66.67, N'Pending'),
(16, 4, 2500.00, N'ETL bridge between SQL Server and MongoDB.',                  100.00, N'Accepted'),
(16, 1, 2550.00, N'Can build CDC ETL pipeline.',                                 100.00, N'Rejected');
GO

-- 8. Contracts (15 rows >= 15, covering Completed+Paid, Active, Offered, Cancelled)
INSERT INTO dbo.contracts (proposal_id, agreed_amount, commission_rate, commission_amount, freelancer_payout, status, payment_status, completed_at, paid_at) VALUES
(1,  2800.00, 0.0500, 140.00, 2660.00, N'Completed', N'Paid',   DATEADD(DAY, -40, SYSDATETIME()), DATEADD(DAY, -39, SYSDATETIME())),
(3,  2100.00, 0.1000, 210.00, 1890.00, N'Completed', N'Paid',   DATEADD(DAY, -35, SYSDATETIME()), DATEADD(DAY, -34, SYSDATETIME())),
(5,  3800.00, 0.1000, 380.00, 3420.00, N'Completed', N'Paid',   DATEADD(DAY, -30, SYSDATETIME()), DATEADD(DAY, -29, SYSDATETIME())),
(6,  3400.00, 0.1000, 340.00, 3060.00, N'Completed', N'Paid',   DATEADD(DAY, -28, SYSDATETIME()), DATEADD(DAY, -27, SYSDATETIME())),
(7,  2700.00, 0.0500, 135.00, 2565.00, N'Completed', N'Paid',   DATEADD(DAY, -25, SYSDATETIME()), DATEADD(DAY, -24, SYSDATETIME())),
(8,  4200.00, 0.1000, 420.00, 3780.00, N'Completed', N'Paid',   DATEADD(DAY, -20, SYSDATETIME()), DATEADD(DAY, -19, SYSDATETIME())),
(9,  2400.00, 0.0500, 120.00, 2280.00, N'Completed', N'Paid',   DATEADD(DAY, -18, SYSDATETIME()), DATEADD(DAY, -17, SYSDATETIME())),
(10, 2600.00, 0.1000, 260.00, 2340.00, N'Completed', N'Paid',   DATEADD(DAY, -15, SYSDATETIME()), DATEADD(DAY, -14, SYSDATETIME())),
(11, 2300.00, 0.1000, 230.00, 2070.00, N'Completed', N'Paid',   DATEADD(DAY, -12, SYSDATETIME()), DATEADD(DAY, -11, SYSDATETIME())),
(12, 1700.00, 0.1500, 255.00, 1445.00, N'Completed', N'Paid',   DATEADD(DAY, -10, SYSDATETIME()), DATEADD(DAY, -9,  SYSDATETIME())),
(13, 3100.00, NULL,   NULL,   NULL,    N'Active',    N'Unpaid', NULL, NULL),
(14, 3600.00, NULL,   NULL,   NULL,    N'Active',    N'Unpaid', NULL, NULL),
(15, 3500.00, NULL,   NULL,   NULL,    N'Offered',   N'Unpaid', NULL, NULL),
(21, 2500.00, NULL,   NULL,   NULL,    N'Cancelled', N'Unpaid', NULL, NULL);
GO

-- Add one more historical completed job/proposal/contract so contracts table has 15 rows!
INSERT INTO dbo.jobs (client_id, title, description, budget, status) VALUES
(5, N'Interactive Quiz Frontend', N'Build React quiz widget for student dashboard.', 1600.00, N'Completed');
GO
INSERT INTO dbo.job_skills (job_id, skill_id, is_mandatory) VALUES (17, 4, 1), (17, 5, 1);
GO
INSERT INTO dbo.proposals (job_id, freelancer_id, bid_amount, cover_letter, skill_match_score, status) VALUES
(17, 7, 1500.00, N'Will build fast React + TypeScript quiz UI.', 100.00, N'Accepted');
GO
INSERT INTO dbo.contracts (proposal_id, agreed_amount, commission_rate, commission_amount, freelancer_payout, status, payment_status, completed_at, paid_at) VALUES
(23, 1500.00, 0.1500, 225.00, 1275.00, N'Completed', N'Paid', DATEADD(DAY, -5, SYSDATETIME()), DATEADD(DAY, -4, SYSDATETIME()));
GO

-- 9. Reviews (8 rows on Completed contracts)
INSERT INTO dbo.reviews (contract_id, rating, comment) VALUES
(1,  5, N'Flawless ledger migration and thorough documentation.'),
(2,  5, N'Checkout flow is crisp, responsive, and bug-free.'),
(3,  4, N'Solid telemetry pipeline; minor delay in final handoff.'),
(4,  5, N'Accurate churn predictions with clear feature insights.'),
(5,  5, N'Smooth Azure deployment and clean Dockerfiles.'),
(6,  5, N'Thorough audit report with actionable remediation.'),
(7,  4, N'Great API gateway performance under load tests.'),
(10, 5, N'Cut query execution time by 70%.');
GO
