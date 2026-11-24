import os
import sys
from contextlib import contextmanager
import mysql.connector
from mysql.connector import Error, pooling

# Ensure project root is in sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from config import Config

_pool = None

def get_pool():
    """Returns a singleton MySQL connection pool."""
    global _pool
    if _pool is None:
        cfg = Config.get_db_config(include_db=True)
        # Serverless environments run short-lived execution contexts; use pool_size=1 on Vercel
        pool_size = 1 if os.getenv('VERCEL') else 5
        _pool = pooling.MySQLConnectionPool(
            pool_name="shopscope_pool",
            pool_size=pool_size,
            pool_reset_session=True,
            **cfg
        )
    return _pool

def get_connection(include_db=True):
    """
    Establishes and returns a connection to MySQL, using connection pooling
    when connecting to the application database.
    """
    try:
        if include_db:
            try:
                return get_pool().get_connection()
            except Exception:
                # Fallback to direct connection if pool is exhausted or unavailable
                return mysql.connector.connect(**Config.get_db_config(include_db=True))
        else:
            return mysql.connector.connect(**Config.get_db_config(include_db=False))
    except Error as e:
        raise ConnectionError(f"Database connection error: {e}")

@contextmanager
def get_db_cursor(commit=False, dictionary=True):
    """
    Context manager that yields a cursor and automatically handles closing and commit/rollback.
    """
    conn = get_connection(include_db=True)
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield cursor
        if commit:
            conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cursor.close()
        conn.close()

def execute_query(query, params=None, fetchone=False, fetchall=False, commit=False):
    """
    Helper to execute a single query with automatic resource cleanup.
    """
    with get_db_cursor(commit=commit) as cursor:
        cursor.execute(query, params or ())
        if fetchone:
            return cursor.fetchone()
        if fetchall:
            return cursor.fetchall()
        return cursor.lastrowid

def check_mysql_connection():
    """
    Verifies whether MySQL server is reachable.
    Returns (success: bool, message: str).
    """
    try:
        conn = get_connection(include_db=False)
        if conn.is_connected():
            server_info = conn.get_server_info()
            conn.close()
            return True, f"Successfully connected to MySQL Server version {server_info}."
    except Exception as e:
        return False, str(e)
    return False, "Unknown error connecting to MySQL."
