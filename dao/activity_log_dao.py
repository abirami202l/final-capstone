"""MongoDB DAO for marketplace activity logging and analytics."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pymongo.errors import PyMongoError

from exception.marketplace_exceptions import DatabaseConnectionException, InvalidInputException
from util.db_property_util import DBPropertyUtil
from util.mongo_connection_util import MongoConnectionUtil


class ActivityLogDAO:
    """Handles MongoDB persistence and queries for the activity_log collection."""

    def __init__(
        self,
        collection: Any | None = None,
        config_path: str | Path | None = None,
    ) -> None:
        self._collection = collection
        self._config_path = config_path

    def _get_collection(self) -> Any:
        if self._collection is not None:
            return self._collection
        _, _, collection_name = DBPropertyUtil.get_mongo_settings(self._config_path)
        db = MongoConnectionUtil.get_database(self._config_path)
        self._collection = db[collection_name]
        return self._collection

    @staticmethod
    def _serialize_doc(doc: dict[str, Any]) -> dict[str, Any]:
        serialized = dict(doc)
        if "_id" in serialized:
            serialized["_id"] = str(serialized["_id"])
        return serialized

    def log_activity(
        self,
        operation_name: str,
        related_record_id: int | str,
        performed_by: str,
        details: dict[str, Any] | None = None,
        timestamp: datetime | None = None,
    ) -> str:
        """Insert one activity log document for a successful business operation."""
        if not operation_name or not operation_name.strip():
            raise InvalidInputException("operation_name cannot be empty.")
        if not performed_by or not performed_by.strip():
            raise InvalidInputException("performed_by cannot be empty.")

        document = {
            "operation_name": operation_name.strip(),
            "related_record_id": related_record_id,
            "performed_by": performed_by.strip(),
            "timestamp": timestamp or datetime.now(timezone.utc),
            "details": details or {},
        }
        try:
            result = self._get_collection().insert_one(document)
            return str(result.inserted_id)
        except PyMongoError as exc:
            raise DatabaseConnectionException(
                f"Failed to write MongoDB activity log: {exc}"
            ) from exc

    def find_by_record_id(self, record_id: int | str) -> list[dict[str, Any]]:
        """Find activity log documents matching a related record ID."""
        try:
            cursor = (
                self._get_collection()
                .find({"related_record_id": record_id})
                .sort("timestamp", -1)
            )
            return [self._serialize_doc(doc) for doc in cursor]
        except PyMongoError as exc:
            raise DatabaseConnectionException(
                f"Failed to query MongoDB activity log by record ID: {exc}"
            ) from exc

    def find_by_date_range(
        self,
        start_date: datetime,
        end_date: datetime,
    ) -> list[dict[str, Any]]:
        """Find activity log documents within [start_date, end_date]."""
        if start_date > end_date:
            raise InvalidInputException("Start date cannot be later than end date.")
        try:
            cursor = (
                self._get_collection()
                .find({"timestamp": {"$gte": start_date, "$lte": end_date}})
                .sort("timestamp", -1)
            )
            return [self._serialize_doc(doc) for doc in cursor]
        except PyMongoError as exc:
            raise DatabaseConnectionException(
                f"Failed to query MongoDB activity log by date range: {exc}"
            ) from exc

    def find_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        """Return the most recent activity log documents."""
        if limit <= 0:
            raise InvalidInputException("Limit must be a positive integer.")
        try:
            cursor = (
                self._get_collection()
                .find({})
                .sort("timestamp", -1)
                .limit(limit)
            )
            return [self._serialize_doc(doc) for doc in cursor]
        except PyMongoError as exc:
            raise DatabaseConnectionException(
                f"Failed to fetch recent MongoDB activity logs: {exc}"
            ) from exc

    def count_by_operation_type(self) -> list[dict[str, Any]]:
        """Aggregate document counts grouped by operation_name."""
        pipeline = [
            {"$group": {"_id": "$operation_name", "count": {"$sum": 1}}},
            {"$sort": {"count": -1, "_id": 1}},
        ]
        try:
            results = list(self._get_collection().aggregate(pipeline))
            return [
                {"operation_name": row["_id"], "count": row["count"]}
                for row in results
            ]
        except PyMongoError as exc:
            raise DatabaseConnectionException(
                f"Failed to aggregate MongoDB activity log counts: {exc}"
            ) from exc
