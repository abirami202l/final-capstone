"""Static SQL Server connection manager."""

from pathlib import Path
import pyodbc

from exception.marketplace_exceptions import DatabaseConnectionException
from util.db_property_util import DBPropertyUtil


class DBConnectionUtil:
    """Provides a static SQL Server connection created from DBPropertyUtil."""

    _connection: pyodbc.Connection | None = None

    @staticmethod
    def get_connection(config_path: str | Path | None = None) -> pyodbc.Connection:
        """Return an open SQL Server connection, creating it if needed."""
        if DBConnectionUtil._connection is not None:
            try:
                cursor = DBConnectionUtil._connection.cursor()
                cursor.execute("SELECT 1")
                cursor.close()
                return DBConnectionUtil._connection
            except pyodbc.Error:
                DBConnectionUtil._connection = None

        conn_str = DBPropertyUtil.get_connection_string(config_path)
        try:
            DBConnectionUtil._connection = pyodbc.connect(conn_str, autocommit=False)
            return DBConnectionUtil._connection
        except pyodbc.Error as exc:
            raise DatabaseConnectionException(
                f"Unable to connect to SQL Server database: {exc}"
            ) from exc

    @staticmethod
    def close_connection() -> None:
        """Close the cached static SQL Server connection if open."""
        if DBConnectionUtil._connection is not None:
            try:
                DBConnectionUtil._connection.close()
            except pyodbc.Error:
                pass
            finally:
                DBConnectionUtil._connection = None
