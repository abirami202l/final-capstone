"""MongoDB database helper using settings from config.ini."""

from pathlib import Path
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from exception.marketplace_exceptions import DatabaseConnectionException
from util.db_property_util import DBPropertyUtil


class MongoConnectionUtil:
    """Provides access to the configured MongoDB database object."""

    _client: MongoClient | None = None

    @staticmethod
    def get_database(config_path: str | Path | None = None) -> Database:
        """Return the MongoDB Database object configured in config.ini."""
        uri, database_name, _ = DBPropertyUtil.get_mongo_settings(config_path)
        try:
            if MongoConnectionUtil._client is None:
                MongoConnectionUtil._client = MongoClient(uri, serverSelectionTimeoutMS=5000)
            return MongoConnectionUtil._client[database_name]
        except PyMongoError as exc:
            raise DatabaseConnectionException(
                f"Unable to connect to MongoDB: {exc}"
            ) from exc

    @staticmethod
    def close_client() -> None:
        """Close the MongoClient if open."""
        if MongoConnectionUtil._client is not None:
            MongoConnectionUtil._client.close()
            MongoConnectionUtil._client = None
