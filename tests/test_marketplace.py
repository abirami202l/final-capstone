"""Unit tests for Gig Workforce and Freelance Talent Marketplace (TC01-TC08 + MongoDB + Entities)."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from dao.activity_log_dao import ActivityLogDAO
from dao.marketplace_service_impl import MarketplaceServiceImpl
from entity import (
    Client,
    Contract,
    Freelancer,
    FreelancerSkill,
    Job,
    JobSkill,
    Proposal,
    Review,
    Skill,
)
from exception import (
    DuplicateProposalException,
    InvalidContractStateException,
    InvalidInputException,
    MarketplaceException,
    ProposalAcceptanceException,
    RecordNotFoundException,
    ReviewNotAllowedException,
)
from main.main_module import MainModule
from util.db_property_util import DBPropertyUtil


class _FakeInsertResult:
    def __init__(self, inserted_id: str) -> None:
        self.inserted_id = inserted_id


class _FakeMongoCursor:
    def __init__(self, docs: list[dict]) -> None:
        self._docs = list(docs)

    def sort(self, key: str, direction: int) -> "_FakeMongoCursor":
        self._docs.sort(key=lambda d: d.get(key), reverse=(direction < 0))
        return self

    def limit(self, count: int) -> "_FakeMongoCursor":
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(self._docs)


class _FakeMongoCollection:
    """In-memory stand-in for a PyMongo collection supporting insert, find, sort, limit, aggregate."""

    def __init__(self) -> None:
        self.docs: list[dict] = []
        self._seq = 0

    def insert_one(self, doc: dict) -> _FakeInsertResult:
        self._seq += 1
        stored = deepcopy(doc)
        stored["_id"] = f"oid-{self._seq}"
        self.docs.append(stored)
        return _FakeInsertResult(stored["_id"])

    def find(self, query: dict) -> _FakeMongoCursor:
        matched = []
        for doc in self.docs:
            if not query:
                matched.append(deepcopy(doc))
                continue
            ok = True
            for key, cond in query.items():
                val = doc.get(key)
                if isinstance(cond, dict):
                    if "$gte" in cond and val < cond["$gte"]:
                        ok = False
                    if "$lte" in cond and val > cond["$lte"]:
                        ok = False
                elif val != cond:
                    ok = False
            if ok:
                matched.append(deepcopy(doc))
        return _FakeMongoCursor(matched)

    def aggregate(self, pipeline: list[dict]) -> list[dict]:
        counts: dict[str, int] = {}
        for doc in self.docs:
            op = doc["operation_name"]
            counts[op] = counts.get(op, 0) + 1
        rows = [{"_id": op, "count": cnt} for op, cnt in counts.items()]
        rows.sort(key=lambda r: (-r["count"], r["_id"]))
        return rows


class _FakeCursor:
    """In-memory T-SQL cursor simulating parameterized queries and transactions."""

    def __init__(self, conn: "_FakeConnection") -> None:
        self._conn = conn
        self._rows: list[SimpleNamespace] = []

    def execute(self, sql: str, params: tuple = ()) -> "_FakeCursor":
        norm = " ".join(sql.strip().split())
        st = self._conn.working
        now = datetime.now(timezone.utc)
        self._rows = []

        if norm.startswith("SELECT 1 FROM dbo."):
            table_part = norm.split("FROM dbo.")[1].split(" WHERE ")[0]
            if "email = ?" in norm:
                rows = st[table_part]
                self._rows = [SimpleNamespace(one=1) for r in rows if r["email"] == params[0]]
            elif "freelancer_id = ? AND skill_id = ?" in norm:
                self._rows = [
                    SimpleNamespace(one=1)
                    for r in st["freelancer_skills"]
                    if r["freelancer_id"] == params[0] and r["skill_id"] == params[1]
                ]
            elif "job_id = ? AND skill_id = ?" in norm:
                self._rows = [
                    SimpleNamespace(one=1)
                    for r in st["job_skills"]
                    if r["job_id"] == params[0] and r["skill_id"] == params[1]
                ]
            else:
                id_col = norm.split("WHERE ")[1].split(" = ?")[0]
                self._rows = [
                    SimpleNamespace(one=1) for r in st[table_part] if r[id_col] == params[0]
                ]
        elif norm.startswith("INSERT INTO dbo.clients"):
            cid = self._conn.next_id("clients")
            row = {"client_id": cid, "full_name": params[0], "email": params[1], "company_name": params[2], "created_at": now}
            st["clients"].append(row)
            self._rows = [SimpleNamespace(client_id=cid, created_at=now)]
        elif norm.startswith("INSERT INTO dbo.freelancers"):
            fid = self._conn.next_id("freelancers")
            row = {
                "freelancer_id": fid,
                "full_name": params[0],
                "email": params[1],
                "hourly_rate": params[2],
                "lifetime_earnings": params[3],
                "created_at": now,
            }
            st["freelancers"].append(row)
            self._rows = [SimpleNamespace(freelancer_id=fid, created_at=now)]
        elif norm.startswith("SELECT skill_id FROM dbo.skills WHERE skill_name = ?"):
            self._rows = [SimpleNamespace(skill_id=r["skill_id"]) for r in st["skills"] if r["skill_name"] == params[0]]
        elif norm.startswith("INSERT INTO dbo.skills"):
            sid = self._conn.next_id("skills")
            st["skills"].append({"skill_id": sid, "skill_name": params[0], "category": params[1]})
            self._rows = [SimpleNamespace(skill_id=sid)]
        elif norm.startswith("INSERT INTO dbo.freelancer_skills"):
            st["freelancer_skills"].append({"freelancer_id": params[0], "skill_id": params[1], "proficiency_level": params[2]})
        elif norm.startswith("INSERT INTO dbo.jobs"):
            jid = self._conn.next_id("jobs")
            st["jobs"].append({
                "job_id": jid,
                "client_id": params[0],
                "title": params[1],
                "description": params[2],
                "budget": params[3],
                "status": "Open",
                "created_at": now,
            })
            self._rows = [SimpleNamespace(job_id=jid, created_at=now)]
        elif norm.startswith("INSERT INTO dbo.job_skills"):
            is_mandatory = bool(params[2]) if len(params) > 2 else True
            st["job_skills"].append({"job_id": params[0], "skill_id": params[1], "is_mandatory": is_mandatory})
        elif norm.startswith("SELECT job_id, status FROM dbo.jobs WHERE job_id = ?"):
            self._rows = [SimpleNamespace(**r) for r in st["jobs"] if r["job_id"] == params[0]]
        elif norm.startswith("SELECT proposal_id FROM dbo.proposals WHERE job_id = ? AND freelancer_id = ?"):
            self._rows = [
                SimpleNamespace(proposal_id=r["proposal_id"])
                for r in st["proposals"]
                if r["job_id"] == params[0] and r["freelancer_id"] == params[1]
            ]
        elif norm.startswith("SELECT skill_id FROM dbo.job_skills WHERE job_id = ?"):
            self._rows = [SimpleNamespace(skill_id=r["skill_id"]) for r in st["job_skills"] if r["job_id"] == params[0]]
        elif norm.startswith("SELECT skill_id FROM dbo.freelancer_skills WHERE freelancer_id = ?"):
            self._rows = [
                SimpleNamespace(skill_id=r["skill_id"])
                for r in st["freelancer_skills"]
                if r["freelancer_id"] == params[0]
            ]
        elif norm.startswith("INSERT INTO dbo.proposals"):
            pid = self._conn.next_id("proposals")
            st["proposals"].append({
                "proposal_id": pid,
                "job_id": params[0],
                "freelancer_id": params[1],
                "bid_amount": params[2],
                "cover_letter": params[3],
                "skill_match_score": params[4],
                "status": "Pending",
                "submitted_at": now,
            })
            self._rows = [SimpleNamespace(proposal_id=pid, submitted_at=now)]
        elif "FROM dbo.proposals p JOIN dbo.freelancers f" in norm:
            fmap = {f["freelancer_id"]: f for f in st["freelancers"]}
            matched = [
                SimpleNamespace(
                    proposal_id=p["proposal_id"],
                    job_id=p["job_id"],
                    freelancer_id=p["freelancer_id"],
                    freelancer_name=fmap[p["freelancer_id"]]["full_name"],
                    hourly_rate=fmap[p["freelancer_id"]]["hourly_rate"],
                    bid_amount=p["bid_amount"],
                    skill_match_score=p["skill_match_score"],
                    status=p["status"],
                    cover_letter=p["cover_letter"],
                    submitted_at=p["submitted_at"],
                )
                for p in st["proposals"]
                if p["job_id"] == params[0]
            ]
            matched.sort(key=lambda r: (-r.skill_match_score, r.bid_amount, r.proposal_id))
            self._rows = matched
        elif "FROM dbo.proposals p JOIN dbo.jobs j ON j.job_id = p.job_id WHERE p.proposal_id = ?" in norm:
            jmap = {j["job_id"]: j for j in st["jobs"]}
            self._rows = [
                SimpleNamespace(
                    proposal_id=p["proposal_id"],
                    job_id=p["job_id"],
                    freelancer_id=p["freelancer_id"],
                    bid_amount=p["bid_amount"],
                    status=p["status"],
                    job_status=jmap[p["job_id"]]["status"],
                    client_id=jmap[p["job_id"]]["client_id"],
                )
                for p in st["proposals"]
                if p["proposal_id"] == params[0]
            ]
        elif norm.startswith("SELECT proposal_id FROM dbo.proposals WHERE job_id = ? AND status = 'Accepted'"):
            self._rows = [
                SimpleNamespace(proposal_id=p["proposal_id"])
                for p in st["proposals"]
                if p["job_id"] == params[0] and p["status"] == "Accepted"
            ]
        elif norm.startswith("UPDATE dbo.proposals SET status = 'Accepted'"):
            for p in st["proposals"]:
                if p["proposal_id"] == params[0]:
                    p["status"] = "Accepted"
        elif norm.startswith("UPDATE dbo.proposals SET status = 'Rejected'"):
            for p in st["proposals"]:
                if p["job_id"] == params[0] and p["proposal_id"] != params[1]:
                    p["status"] = "Rejected"
        elif norm.startswith("UPDATE dbo.jobs SET status ="):
            new_status = norm.split("SET status = '")[1].split("'")[0]
            for j in st["jobs"]:
                if j["job_id"] == params[0]:
                    j["status"] = new_status
        elif norm.startswith("INSERT INTO dbo.contracts"):
            ctid = self._conn.next_id("contracts")
            row = {
                "contract_id": ctid,
                "proposal_id": params[0],
                "agreed_amount": params[1],
                "commission_rate": None,
                "commission_amount": None,
                "freelancer_payout": None,
                "status": "Offered",
                "payment_status": "Unpaid",
                "created_at": now,
                "completed_at": None,
                "paid_at": None,
            }
            st["contracts"].append(row)
            self._rows = [SimpleNamespace(**row)]
        elif norm.startswith("SELECT contract_id, status FROM dbo.contracts WHERE contract_id = ?"):
            self._rows = [
                SimpleNamespace(contract_id=c["contract_id"], status=c["status"])
                for c in st["contracts"]
                if c["contract_id"] == params[0]
            ]
        elif norm.startswith("UPDATE dbo.contracts SET status = 'Active'"):
            for c in st["contracts"]:
                if c["contract_id"] == params[0]:
                    c["status"] = "Active"
                    self._rows = [SimpleNamespace(**c)]
        elif "FROM dbo.contracts c JOIN dbo.proposals p ON p.proposal_id = c.proposal_id JOIN dbo.freelancers f" in norm:
            pmap = {p["proposal_id"]: p for p in st["proposals"]}
            fmap = {f["freelancer_id"]: f for f in st["freelancers"]}
            jmap = {j["job_id"]: j for j in st["jobs"]}
            for c in st["contracts"]:
                if c["contract_id"] == params[0]:
                    p = pmap[c["proposal_id"]]
                    f = fmap[p["freelancer_id"]]
                    j = jmap[p["job_id"]]
                    self._rows = [
                        SimpleNamespace(
                            contract_id=c["contract_id"],
                            proposal_id=c["proposal_id"],
                            agreed_amount=c["agreed_amount"],
                            status=c["status"],
                            payment_status=c["payment_status"],
                            job_id=p["job_id"],
                            freelancer_id=p["freelancer_id"],
                            lifetime_earnings=f["lifetime_earnings"],
                            client_id=j["client_id"],
                        )
                    ]
        elif norm.startswith("UPDATE dbo.contracts SET status = 'Completed'"):
            for c in st["contracts"]:
                if c["contract_id"] == params[3]:
                    c["status"] = "Completed"
                    c["payment_status"] = "Paid"
                    c["commission_rate"] = params[0]
                    c["commission_amount"] = params[1]
                    c["freelancer_payout"] = params[2]
                    c["completed_at"] = now
                    c["paid_at"] = now
                    self._rows = [SimpleNamespace(**c)]
        elif norm.startswith("UPDATE dbo.freelancers SET lifetime_earnings = lifetime_earnings + ?"):
            for f in st["freelancers"]:
                if f["freelancer_id"] == params[1]:
                    f["lifetime_earnings"] += params[0]
        elif "SELECT c.contract_id, c.status, p.job_id FROM dbo.contracts c" in norm:
            pmap = {p["proposal_id"]: p for p in st["proposals"]}
            self._rows = [
                SimpleNamespace(contract_id=c["contract_id"], status=c["status"], job_id=pmap[c["proposal_id"]]["job_id"])
                for c in st["contracts"]
                if c["contract_id"] == params[0]
            ]
        elif norm.startswith("UPDATE dbo.contracts SET status = 'Cancelled'"):
            for c in st["contracts"]:
                if c["contract_id"] == params[0]:
                    c["status"] = "Cancelled"
                    self._rows = [SimpleNamespace(**c)]
        elif "FROM dbo.contracts c JOIN dbo.proposals p ON p.proposal_id = c.proposal_id JOIN dbo.jobs j" in norm:
            pmap = {p["proposal_id"]: p for p in st["proposals"]}
            jmap = {j["job_id"]: j for j in st["jobs"]}
            for c in st["contracts"]:
                if c["contract_id"] == params[0]:
                    p = pmap[c["proposal_id"]]
                    j = jmap[p["job_id"]]
                    self._rows = [SimpleNamespace(contract_id=c["contract_id"], status=c["status"], client_id=j["client_id"])]
        elif norm.startswith("SELECT review_id FROM dbo.reviews WHERE contract_id = ?"):
            self._rows = [SimpleNamespace(review_id=r["review_id"]) for r in st["reviews"] if r["contract_id"] == params[0]]
        elif norm.startswith("INSERT INTO dbo.reviews"):
            rid = self._conn.next_id("reviews")
            st["reviews"].append({"review_id": rid, "contract_id": params[0], "rating": params[1], "comment": params[2], "reviewed_at": now})
            self._rows = [SimpleNamespace(review_id=rid, reviewed_at=now)]
        elif "WITH job_req AS (" in norm:
            req_skills = [js["skill_id"] for js in st["job_skills"] if js["job_id"] == params[0]]
            req_count = len(req_skills)
            req_set = set(req_skills)
            limit = params[1]
            pmap = {p["proposal_id"]: p for p in st["proposals"]}
            cmap = {c["contract_id"]: c for c in st["contracts"]}
            rows = []
            for f in st["freelancers"]:
                fid = f["freelancer_id"]
                f_skills = {fs["skill_id"] for fs in st["freelancer_skills"] if fs["freelancer_id"] == fid}
                matched = len(req_set.intersection(f_skills))
                score = (
                    (Decimal(matched) * Decimal("100") / Decimal(req_count)).quantize(Decimal("0.01"))
                    if req_count else Decimal("100.00")
                )
                f_reviews = [r for r in st["reviews"] if pmap[cmap[r["contract_id"]]["proposal_id"]]["freelancer_id"] == fid]
                avg_r = (
                    (sum(Decimal(r["rating"]) for r in f_reviews) / Decimal(len(f_reviews))).quantize(Decimal("0.01"))
                    if f_reviews else Decimal("0.00")
                )
                rows.append(SimpleNamespace(
                    freelancer_id=fid,
                    full_name=f["full_name"],
                    hourly_rate=f["hourly_rate"],
                    lifetime_earnings=f["lifetime_earnings"],
                    matched_skills=matched,
                    required_skills=req_count,
                    skill_match_score=score,
                    avg_rating=avg_r,
                ))
            rows.sort(key=lambda r: (-r.skill_match_score, -r.avg_rating, r.hourly_rate))
            self._rows = rows[:limit]
        elif "FROM dbo.vw_top_freelancers" in norm:
            pmap = {p["proposal_id"]: p for p in st["proposals"]}
            cmap = {c["contract_id"]: c for c in st["contracts"]}
            rows = []
            for f in st["freelancers"]:
                fid = f["freelancer_id"]
                f_contracts = [c for c in st["contracts"] if pmap[c["proposal_id"]]["freelancer_id"] == fid]
                completed = sum(1 for c in f_contracts if c["status"] == "Completed")
                payouts = sum((c["freelancer_payout"] or Decimal("0.00")) for c in f_contracts if c["payment_status"] == "Paid")
                f_reviews = [r for r in st["reviews"] if pmap[cmap[r["contract_id"]]["proposal_id"]]["freelancer_id"] == fid]
                avg_r = (
                    (sum(Decimal(r["rating"]) for r in f_reviews) / Decimal(len(f_reviews))).quantize(Decimal("0.01"))
                    if f_reviews else Decimal("0.00")
                )
                rows.append(SimpleNamespace(
                    freelancer_id=fid,
                    full_name=f["full_name"],
                    email=f["email"],
                    hourly_rate=f["hourly_rate"],
                    lifetime_earnings=f["lifetime_earnings"],
                    completed_contracts=completed,
                    total_net_payouts=payouts,
                    average_rating=avg_r,
                    review_count=len(f_reviews),
                ))
            rows.sort(key=lambda r: (-r.lifetime_earnings, -r.average_rating, -r.completed_contracts))
            self._rows = rows
        elif "FROM dbo.vw_job_fill_rate" in norm:
            jobs = st["jobs"]
            total = len(jobs)
            filled = sum(1 for j in jobs if j["status"] in {"In Progress", "Completed"})
            pct = (Decimal(filled) * Decimal("100") / Decimal(total)).quantize(Decimal("0.01")) if total else Decimal("0.00")
            self._rows = [SimpleNamespace(
                total_jobs=total,
                open_jobs=sum(1 for j in jobs if j["status"] == "Open"),
                filled_jobs=filled,
                completed_jobs=sum(1 for j in jobs if j["status"] == "Completed"),
                cancelled_jobs=sum(1 for j in jobs if j["status"] == "Cancelled"),
                fill_rate_percent=pct,
            )]
        elif "FROM dbo.clients c LEFT JOIN dbo.jobs j" in norm:
            rows = []
            for c in st["clients"]:
                c_jobs = [j for j in st["jobs"] if j["client_id"] == c["client_id"]]
                total = len(c_jobs)
                filled = sum(1 for j in c_jobs if j["status"] in {"In Progress", "Completed"})
                pct = (Decimal(filled) * Decimal("100") / Decimal(total)).quantize(Decimal("0.01")) if total else Decimal("0.00")
                rows.append(SimpleNamespace(
                    client_id=c["client_id"],
                    client_name=c["full_name"],
                    company_name=c["company_name"],
                    total_jobs=total,
                    filled_jobs=filled,
                    fill_rate_percent=pct,
                ))
            self._rows = rows
        elif "FROM dbo.vw_skill_demand_supply" in norm:
            rows = []
            for s in st["skills"]:
                sid = s["skill_id"]
                demand = len({js["job_id"] for js in st["job_skills"] if js["skill_id"] == sid})
                supply = len({fs["freelancer_id"] for fs in st["freelancer_skills"] if fs["skill_id"] == sid})
                rows.append(SimpleNamespace(
                    skill_id=sid,
                    skill_name=s["skill_name"],
                    category=s["category"],
                    demand_job_count=demand,
                    supply_freelancer_count=supply,
                    supply_surplus_or_gap=supply - demand,
                ))
            rows.sort(key=lambda r: (-r.demand_job_count, -r.supply_freelancer_count))
            self._rows = rows
        return self

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def close(self) -> None:
        pass


class _FakeConnection:
    def __init__(self) -> None:
        self.committed: dict[str, list[dict]] = {
            "clients": [],
            "freelancers": [],
            "skills": [],
            "freelancer_skills": [],
            "jobs": [],
            "job_skills": [],
            "proposals": [],
            "contracts": [],
            "reviews": [],
        }
        self.working = deepcopy(self.committed)
        self._ids: dict[str, int] = {}

    def next_id(self, table: str) -> int:
        self._ids[table] = self._ids.get(table, 0) + 1
        return self._ids[table]

    def cursor(self) -> _FakeCursor:
        return _FakeCursor(self)

    def commit(self) -> None:
        self.committed = deepcopy(self.working)

    def rollback(self) -> None:
        self.working = deepcopy(self.committed)


class TestMarketplace(unittest.TestCase):
    """Comprehensive unit tests covering TC01-TC08, MongoDB Activity Log, and Entities."""

    def setUp(self) -> None:
        self.conn = _FakeConnection()
        self.mongo_collection = _FakeMongoCollection()
        self.log_dao = ActivityLogDAO(collection=self.mongo_collection)
        self.service = MarketplaceServiceImpl(
            connection=self.conn,
            activity_log_dao=self.log_dao,
        )

        # Seed clean baseline records for every test
        self.client = self.service.register_client(
            Client(full_name="Aarav Mehta", email="aarav@finpulse.io", company_name="FinPulse")
        )
        self.skill_py = self.service.add_skill(Skill(skill_name="Python", category="Backend"))
        self.skill_sql = self.service.add_skill(Skill(skill_name="SQL Server", category="Database"))

        self.bronze_fl = self.service.register_freelancer(
            Freelancer(
                full_name="Carlos Bronze",
                email="carlos@dev.io",
                hourly_rate=Decimal("40.00"),
                lifetime_earnings=Decimal("1000.00"),
            )
        )
        self.silver_fl = self.service.register_freelancer(
            Freelancer(
                full_name="Maya Silver",
                email="maya@dev.io",
                hourly_rate=Decimal("60.00"),
                lifetime_earnings=Decimal("10000.00"),
            )
        )
        self.gold_fl = self.service.register_freelancer(
            Freelancer(
                full_name="Rohan Gold",
                email="rohan@dev.io",
                hourly_rate=Decimal("80.00"),
                lifetime_earnings=Decimal("25000.00"),
            )
        )

        self.service.assign_skill_to_freelancer(self.bronze_fl.freelancer_id, self.skill_py.skill_id, "Expert")
        self.service.assign_skill_to_freelancer(self.silver_fl.freelancer_id, self.skill_py.skill_id, "Expert")
        self.service.assign_skill_to_freelancer(self.silver_fl.freelancer_id, self.skill_sql.skill_id, "Expert")
        self.service.assign_skill_to_freelancer(self.gold_fl.freelancer_id, self.skill_sql.skill_id, "Intermediate")

        self.job = self.service.post_job(
            Job(
                client_id=self.client.client_id,
                title="Data API",
                description="Build Python + SQL Server API",
                budget=Decimal("2000.00"),
            ),
            required_skill_ids=[self.skill_py.skill_id, self.skill_sql.skill_id],
        )

    # TC01: BR1 - Only one proposal accepted per job, others rejected
    def test_tc01_br1_accept_proposal_allows_first_and_rejects_competing(self) -> None:
        p1 = self.service.submit_proposal(
            Proposal(job_id=self.job.job_id, freelancer_id=self.silver_fl.freelancer_id, bid_amount=Decimal("1800.00"), cover_letter="Full stack match")
        )
        p2 = self.service.submit_proposal(
            Proposal(job_id=self.job.job_id, freelancer_id=self.bronze_fl.freelancer_id, bid_amount=Decimal("1500.00"), cover_letter="Python specialist")
        )
        contract = self.service.accept_proposal(p1.proposal_id)
        self.assertEqual(contract.status, "Offered")
        self.assertEqual(contract.agreed_amount, Decimal("1800.00"))

        ranked = self.service.list_proposals_for_job_ranked(self.job.job_id)
        statuses = {r["proposal_id"]: r["status"] for r in ranked}
        self.assertEqual(statuses[p1.proposal_id], "Accepted")
        self.assertEqual(statuses[p2.proposal_id], "Rejected")

    def test_tc01_br1_second_acceptance_raises_exception(self) -> None:
        p1 = self.service.submit_proposal(
            Proposal(job_id=self.job.job_id, freelancer_id=self.silver_fl.freelancer_id, bid_amount=Decimal("1800.00"), cover_letter="First")
        )
        p2 = self.service.submit_proposal(
            Proposal(job_id=self.job.job_id, freelancer_id=self.bronze_fl.freelancer_id, bid_amount=Decimal("1700.00"), cover_letter="Second")
        )
        self.service.accept_proposal(p1.proposal_id)
        with self.assertRaises(ProposalAcceptanceException):
            self.service.accept_proposal(p2.proposal_id)

    # TC02: BR2 - One proposal per freelancer per job
    def test_tc02_br2_submit_proposal_allows_unique_and_computes_match(self) -> None:
        p = self.service.submit_proposal(
            Proposal(job_id=self.job.job_id, freelancer_id=self.silver_fl.freelancer_id, bid_amount=Decimal("1900.00"), cover_letter="100% match")
        )
        self.assertEqual(p.skill_match_score, Decimal("100.00"))
        self.assertEqual(p.status, "Pending")

    def test_tc02_br2_duplicate_proposal_raises_exception(self) -> None:
        self.service.submit_proposal(
            Proposal(job_id=self.job.job_id, freelancer_id=self.bronze_fl.freelancer_id, bid_amount=Decimal("1500.00"), cover_letter="Bid 1")
        )
        with self.assertRaises(DuplicateProposalException):
            self.service.submit_proposal(
                Proposal(job_id=self.job.job_id, freelancer_id=self.bronze_fl.freelancer_id, bid_amount=Decimal("1400.00"), cover_letter="Bid 2")
            )

    # TC03: BR3 - Review allowed only once, after contract completion
    def test_tc03_br3_review_allowed_after_completion(self) -> None:
        p = self.service.submit_proposal(
            Proposal(job_id=self.job.job_id, freelancer_id=self.silver_fl.freelancer_id, bid_amount=Decimal("1800.00"), cover_letter="Ready")
        )
        c = self.service.accept_proposal(p.proposal_id)
        self.service.activate_contract(c.contract_id)
        self.service.complete_and_pay_contract(c.contract_id)

        review = self.service.add_review(Review(contract_id=c.contract_id, rating=5, comment="Excellent delivery"))
        self.assertGreater(review.review_id, 0)
        self.assertEqual(review.rating, 5)

    def test_tc03_br3_review_before_completion_and_duplicate_rejected(self) -> None:
        p = self.service.submit_proposal(
            Proposal(job_id=self.job.job_id, freelancer_id=self.silver_fl.freelancer_id, bid_amount=Decimal("1800.00"), cover_letter="Ready")
        )
        c = self.service.accept_proposal(p.proposal_id)
        self.service.activate_contract(c.contract_id)

        with self.assertRaises(ReviewNotAllowedException):
            self.service.add_review(Review(contract_id=c.contract_id, rating=5, comment="Too early"))

        self.service.complete_and_pay_contract(c.contract_id)
        self.service.add_review(Review(contract_id=c.contract_id, rating=5, comment="First review"))
        with self.assertRaises(ReviewNotAllowedException):
            self.service.add_review(Review(contract_id=c.contract_id, rating=4, comment="Duplicate review"))

    # TC04: BR4 - Tiered commission rate & payment validation
    def test_tc04_br4_tiered_commission_rates_for_bronze_silver_gold(self) -> None:
        self.assertEqual(MarketplaceServiceImpl.calculate_commission_rate(Decimal("1000.00")), Decimal("0.1500"))
        self.assertEqual(MarketplaceServiceImpl.calculate_commission_rate(Decimal("10000.00")), Decimal("0.1000"))
        self.assertEqual(MarketplaceServiceImpl.calculate_commission_rate(Decimal("25000.00")), Decimal("0.0500"))

        rate, comm, payout = MarketplaceServiceImpl.calculate_commission_breakdown(
            Decimal("2000.00"), Decimal("10000.00")
        )
        self.assertEqual(rate, Decimal("0.1000"))
        self.assertEqual(comm, Decimal("200.00"))
        self.assertEqual(payout, Decimal("1800.00"))

    def test_tc04_br4_negative_earnings_or_non_active_payment_raises_exception(self) -> None:
        with self.assertRaises(InvalidContractStateException):
            MarketplaceServiceImpl.calculate_commission_rate(Decimal("-1.00"))

        p = self.service.submit_proposal(
            Proposal(job_id=self.job.job_id, freelancer_id=self.bronze_fl.freelancer_id, bid_amount=Decimal("1000.00"), cover_letter="Bid")
        )
        offered = self.service.accept_proposal(p.proposal_id)
        with self.assertRaises(InvalidContractStateException):
            self.service.complete_and_pay_contract(offered.contract_id)

    # TC05: Core logic - Lifecycle changes and calculations (2+ sets of values)
    def test_tc05_core_logic_lifecycle_and_calculations(self) -> None:
        # Set 1: Bronze freelancer full lifecycle Offered -> Active -> Completed
        p1 = self.service.submit_proposal(
            Proposal(job_id=self.job.job_id, freelancer_id=self.bronze_fl.freelancer_id, bid_amount=Decimal("1000.00"), cover_letter="Bronze bid")
        )
        self.assertEqual(p1.skill_match_score, Decimal("50.00"))
        c1 = self.service.accept_proposal(p1.proposal_id)
        self.assertEqual(c1.status, "Offered")
        c1 = self.service.activate_contract(c1.contract_id)
        self.assertEqual(c1.status, "Active")
        c1 = self.service.complete_and_pay_contract(c1.contract_id)
        self.assertEqual(c1.status, "Completed")
        self.assertEqual(c1.payment_status, "Paid")
        self.assertEqual(c1.commission_amount, Decimal("150.00"))
        self.assertEqual(c1.freelancer_payout, Decimal("850.00"))

        # Set 2: Gold freelancer lifecycle Offered -> Cancelled
        job2 = self.service.post_job(
            Job(client_id=self.client.client_id, title="SQL Tuning", description="Tune DB", budget=Decimal("3000.00")),
            required_skill_ids=[self.skill_sql.skill_id],
        )
        p2 = self.service.submit_proposal(
            Proposal(job_id=job2.job_id, freelancer_id=self.gold_fl.freelancer_id, bid_amount=Decimal("2500.00"), cover_letter="Gold bid")
        )
        self.assertEqual(p2.skill_match_score, Decimal("100.00"))
        c2 = self.service.accept_proposal(p2.proposal_id)
        cancelled = self.service.cancel_contract(c2.contract_id)
        self.assertEqual(cancelled.status, "Cancelled")

    # TC06: Reports R1-R3
    def test_tc06_reports_r1_r2_r3_return_expected_results(self) -> None:
        p = self.service.submit_proposal(
            Proposal(job_id=self.job.job_id, freelancer_id=self.silver_fl.freelancer_id, bid_amount=Decimal("1800.00"), cover_letter="Great match")
        )
        c = self.service.accept_proposal(p.proposal_id)
        self.service.activate_contract(c.contract_id)
        self.service.complete_and_pay_contract(c.contract_id)
        self.service.add_review(Review(contract_id=c.contract_id, rating=5, comment="Awesome"))

        r1 = self.service.get_top_freelancers_report()
        self.assertEqual(r1[0]["freelancer_id"], self.gold_fl.freelancer_id)
        silver_row = next(r for r in r1 if r["freelancer_id"] == self.silver_fl.freelancer_id)
        self.assertEqual(silver_row["completed_contracts"], 1)
        self.assertEqual(silver_row["average_rating"], Decimal("5.00"))

        r2 = self.service.get_job_fill_rate_report()
        self.assertEqual(r2["summary"]["total_jobs"], 1)
        self.assertEqual(r2["summary"]["filled_jobs"], 1)
        self.assertEqual(r2["summary"]["fill_rate_percent"], Decimal("100.00"))

        r3 = self.service.get_skill_demand_supply_report()
        py_row = next(r for r in r3 if r["skill_name"] == "Python")
        self.assertEqual(py_row["demand_job_count"], 1)
        self.assertEqual(py_row["supply_freelancer_count"], 2)
        self.assertEqual(py_row["supply_surplus_or_gap"], 1)

    # TC07: Not-found exception for non-existent IDs
    def test_tc07_non_existent_ids_raise_record_not_found(self) -> None:
        with self.assertRaises(RecordNotFoundException):
            self.service.accept_proposal(9999)
        with self.assertRaises(RecordNotFoundException):
            self.service.activate_contract(9999)
        with self.assertRaises(RecordNotFoundException):
            self.service.complete_and_pay_contract(9999)
        with self.assertRaises(RecordNotFoundException):
            self.service.add_review(Review(contract_id=9999, rating=5, comment="Missing"))

    # TC08: Input validation rejects empty/invalid inputs
    def test_tc08_validation_rejects_empty_and_invalid_inputs(self) -> None:
        with self.assertRaises(InvalidInputException):
            self.service.register_client(Client(full_name="   ", email="x@y.com"))
        with self.assertRaises(InvalidInputException):
            self.service.register_client(Client(full_name="Valid", email="invalid-email"))
        with self.assertRaises(InvalidInputException):
            self.service.register_freelancer(Freelancer(full_name="F", email="f@x.com", hourly_rate=Decimal("0.00")))
        with self.assertRaises(InvalidInputException):
            self.service.post_job(Job(client_id=self.client.client_id, title="T", description="D", budget=100.5))  # type: ignore[arg-type]
        with self.assertRaises(InvalidInputException):
            self.service.add_review(Review(contract_id=1, rating=6, comment="Out of range"))

    # Additional Tests: MongoDB Activity Log, Entities, Config Reader, MainModule validation
    def test_mongodb_activity_log_insert_find_and_aggregation(self) -> None:
        now = datetime.now(timezone.utc)
        by_job = self.service.find_activity_logs_by_record_id(self.job.job_id)
        self.assertTrue(any(d["operation_name"] == "POST_JOB" for d in by_job))

        in_range = self.service.find_activity_logs_by_date_range(
            now - timedelta(minutes=5), now + timedelta(minutes=5)
        )
        self.assertGreaterEqual(len(in_range), 7)

        with self.assertRaises(InvalidInputException):
            self.service.find_activity_logs_by_date_range(now, now - timedelta(days=1))

        counts = self.service.get_activity_counts_by_operation()
        counts_map = {row["operation_name"]: row["count"] for row in counts}
        self.assertEqual(counts_map["REGISTER_FREELANCER"], 3)
        self.assertEqual(counts_map["POST_JOB"], 1)

    def test_entity_constructors_and_properties(self) -> None:
        c = Client()
        c.full_name = "Test Client"
        self.assertEqual(c.full_name, "Test Client")

        fs = FreelancerSkill(freelancer_id=1, skill_id=2, proficiency_level="Expert")
        self.assertEqual(fs.proficiency_level, "Expert")

        js = JobSkill(job_id=1, skill_id=2, is_mandatory=False)
        self.assertFalse(js.is_mandatory)

        ct = Contract(contract_id=1, proposal_id=2, agreed_amount=Decimal("500.00"))
        self.assertEqual(ct.status, "Offered")

    def test_config_reader_builds_sql_and_mongo_settings(self) -> None:
        cfg_path = Path(__file__).resolve().parent.parent / "config.ini"
        conn_str = DBPropertyUtil.get_connection_string(cfg_path)
        self.assertIn("GigMarketplaceDB", conn_str)
        uri, db_name, coll = DBPropertyUtil.get_mongo_settings(cfg_path)
        self.assertTrue(uri.startswith("mongodb+srv://"))
        self.assertEqual(db_name, "gig_marketplace_logs")
        self.assertEqual(coll, "activity_log")

    def test_main_module_prompts_reject_bad_input(self) -> None:
        with patch("builtins.input", return_value="abc"):
            with self.assertRaises(InvalidInputException):
                MainModule._prompt_int("Test ID")
        with patch("builtins.input", return_value="-5.00"):
            with self.assertRaises(InvalidInputException):
                MainModule._prompt_decimal("Amount")
        with patch("builtins.input", return_value="not-a-date"):
            with self.assertRaises(InvalidInputException):
                MainModule._prompt_date("Date")

    def test_optional_extra_suggest_top_freelancers_and_menu_never_crashes(self) -> None:
        suggestions = self.service.suggest_top_freelancers_for_job(self.job.job_id, limit=5)
        self.assertEqual(suggestions[0]["freelancer_id"], self.silver_fl.freelancer_id)
        self.assertEqual(suggestions[0]["skill_match_score"], Decimal("100.00"))

        app = MainModule(service=self.service)
        with patch("builtins.input", side_effect=["bad", "8", "9999", "0"]):
            app.run()


if __name__ == "__main__":
    unittest.main()
