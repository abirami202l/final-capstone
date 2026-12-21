-- ============================================================================
-- Gig Workforce and Freelance Talent Marketplace
-- Report Queries (T-SQL / Microsoft SQL Server)
-- ============================================================================

USE GigMarketplaceDB;
GO

-- R1: Top freelancers by earnings and rating (using view vw_top_freelancers)
SELECT
    freelancer_id,
    full_name,
    email,
    hourly_rate,
    lifetime_earnings,
    completed_contracts,
    total_net_payouts,
    COALESCE(average_rating, 0.00) AS average_rating,
    review_count
FROM dbo.vw_top_freelancers
ORDER BY lifetime_earnings DESC, average_rating DESC, completed_contracts DESC;
GO

-- R2: Job fill rate (overall and breakdown by client)
SELECT
    total_jobs,
    open_jobs,
    filled_jobs,
    completed_jobs,
    cancelled_jobs,
    fill_rate_percent
FROM dbo.vw_job_fill_rate;
GO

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
ORDER BY fill_rate_percent DESC, total_jobs DESC;
GO

-- R3: Skill demand compared with skill supply (using view vw_skill_demand_supply)
SELECT
    skill_id,
    skill_name,
    category,
    demand_job_count,
    supply_freelancer_count,
    supply_surplus_or_gap
FROM dbo.vw_skill_demand_supply
ORDER BY demand_job_count DESC, supply_freelancer_count DESC;
GO
