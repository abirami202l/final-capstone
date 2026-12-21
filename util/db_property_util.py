"""Utility for reading SQL Server and MongoDB connection settings from config.ini."""

import configparser
from pathlib import Path

from exception.marketplace_exceptions import DatabaseConnectionException


class DBPropertyUtil:
    """Reads database configuration properties from a settings file."""

    DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.ini"

    @staticmethod
    def _load_config(config_path: str | Path | None = None) -> configparser.ConfigParser:
        path = Path(config_path) if config_path else DBPropertyUtil.DEFAULT_CONFIG_PATH
        if not path.exists():
            raise DatabaseConnectionException(f"Configuration file not found: {path}")

        parser = configparser.ConfigParser()
        parser.read(path, encoding="utf-8")
        return parser

    @staticmethod
    def get_connection_string(config_path: str | Path | None = None) -> str:
        """Build and return a pyodbc SQL Server connection string from config.ini."""
        parser = DBPropertyUtil._load_config(config_path)
        if not parser.has_section("sqlserver"):
            raise DatabaseConnectionException("Missing [sqlserver] section in configuration file.")

        cfg = parser["sqlserver"]
        driver = cfg.get("driver", "ODBC Driver 18 for SQL Server").strip()
        hostname = cfg.get("hostname", "").strip()
        port = cfg.get("port", "").strip()
        database = cfg.get("database", "").strip()
        username = cfg.get("username", "").strip()
        password = cfg.get("password", "").strip()
        trusted = cfg.get("trusted_connection", "no").strip().lower() in {"yes", "true", "1"}
        trust_cert = cfg.get("trust_server_certificate", "yes").strip().lower() in {"yes", "true", "1"}

        if not hostname or not database:
            raise DatabaseConnectionException("SQL Server hostname and database name are required.")

        # Named instances (e.g., localhost\SQLEXPRESS) use instance resolution;
        # plain hostnames append ",port" when port is specified.
        server_part = hostname if ("\\" in hostname or not port) else f"{hostname},{port}"

        parts = [
            f"DRIVER={{{driver}}}",
            f"SERVER={server_part}",
            f"DATABASE={database}",
        ]
        if trusted or not username:
            parts.append("Trusted_Connection=yes")
        else:
            parts.append(f"UID={username}")
            parts.append(f"PWD={password}")

        if trust_cert:
            parts.append("TrustServerCertificate=yes")

        return ";".join(parts) + ";"

    @staticmethod
    def get_mongo_settings(config_path: str | Path | None = None) -> tuple[str, str, str]:
        """Return (uri, database_name, collection_name) for MongoDB from config.ini."""
        parser = DBPropertyUtil._load_config(config_path)
        if not parser.has_section("mongodb"):
            raise DatabaseConnectionException("Missing [mongodb] section in configuration file.")

        cfg = parser["mongodb"]
        uri = cfg.get("uri", "").strip()
        database = cfg.get("database", "").strip()
        collection = cfg.get("collection", "activity_log").strip()

        if not uri or not database:
            raise DatabaseConnectionException("MongoDB uri and database name are required.")

        return uri, database, collection
