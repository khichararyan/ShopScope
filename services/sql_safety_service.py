"""
ShopScope SQL Safety and Query Analysis Service
Provides deep parsing, multi-statement rejection, DDL protection,
read-only enforcement, and practice-table write fencing for Database Lab.
"""
import re
import time
from typing import Dict, Any, Tuple, List, Optional

# Destructive and dangerous keywords completely prohibited in SQL Lab
DISALLOWED_COMMANDS = {
    'DROP', 'TRUNCATE', 'ALTER', 'GRANT', 'REVOKE',
    'CREATE USER', 'DROP USER', 'FLUSH', 'SHUTDOWN',
    'INTO OUTFILE', 'INTO DUMPFILE', 'LOAD DATA', 'LOAD_FILE'
}

# Tables where INSERT, UPDATE, and DELETE are strictly permitted in write_practice mode
ALLOWED_PRACTICE_TABLES = {
    'practice_departments',
    'practice_employees',
    'practice_projects',
    'practice_students',
    'practice_courses',
    'practice_enrollments'
}

# Protected ShopScope core production tables where writes are NEVER allowed via SQL Lab
PROTECTED_CORE_TABLES = {
    'customers', 'products', 'categories', 'subcategories',
    'orders', 'order_items', 'retailers', 'retailer_products',
    'price_history', 'reviews', 'cart', 'cart_items',
    'analysis_history', 'price_drop_alerts', 'retailer_price_history',
    'exchange_rates'
}


class SqlSafetyService:
    """Validates and enforces strict guardrails on user-submitted SQL in the Database Lab."""

    @classmethod
    def strip_sql_comments(cls, sql: str) -> str:
        """Removes single-line and multi-line SQL comments."""
        if not sql:
            return ""
        # Remove multi-line comments /* ... */
        cleaned = re.sub(r'/\*.*?\*/', ' ', sql, flags=re.DOTALL)
        # Remove single-line comments -- ...
        cleaned = re.sub(r'--[^\n]*', ' ', cleaned)
        # Remove # comments (MySQL style)
        cleaned = re.sub(r'#[^\n]*', ' ', cleaned)
        return cleaned.strip()

    @classmethod
    def split_statements(cls, sql: str) -> List[str]:
        """
        Splits SQL by semicolons while respecting quotes (' and ").
        Returns a list of non-empty statement strings.
        """
        statements = []
        current = []
        in_single = False
        in_double = False
        in_backtick = False
        escape = False

        for char in sql:
            if escape:
                current.append(char)
                escape = False
                continue

            if char == '\\':
                current.append(char)
                escape = True
                continue

            if char == "'" and not in_double and not in_backtick:
                in_single = not in_single
                current.append(char)
            elif char == '"' and not in_single and not in_backtick:
                in_double = not in_double
                current.append(char)
            elif char == '`' and not in_single and not in_double:
                in_backtick = not in_backtick
                current.append(char)
            elif char == ';' and not in_single and not in_double and not in_backtick:
                stmt = "".join(current).strip()
                if stmt:
                    statements.append(stmt)
                current = []
            else:
                current.append(char)

        last_stmt = "".join(current).strip()
        if last_stmt:
            statements.append(last_stmt)

        return statements

    @classmethod
    def get_statement_type(cls, sql: str) -> str:
        """Returns the primary SQL command verb in uppercase (SELECT, INSERT, UPDATE, etc.)."""
        stripped = cls.strip_sql_comments(sql).strip()
        tokens = stripped.split()
        if not tokens:
            return ""
        verb = tokens[0].upper()
        # Handle WITH CTEs: WITH ... SELECT
        if verb == 'WITH':
            return 'SELECT'
        return verb

    @classmethod
    def extract_table_names(cls, sql: str) -> List[str]:
        """Extracts table names mentioned in FROM, JOIN, INTO, and UPDATE clauses."""
        stripped = cls.strip_sql_comments(sql)
        patterns = [
            r'\bFROM\s+([`a-zA-Z0-9_]+)',
            r'\bJOIN\s+([`a-zA-Z0-9_]+)',
            r'\bINTO\s+([`a-zA-Z0-9_]+)',
            r'\bUPDATE\s+([`a-zA-Z0-9_]+)'
        ]
        found = set()
        for p in patterns:
            matches = re.findall(p, stripped, re.IGNORECASE)
            for m in matches:
                clean_name = m.replace('`', '').strip().lower()
                found.add(clean_name)
        return list(found)

    @classmethod
    def validate_query(cls, sql_query: str, execution_mode: str = 'read_only') -> Tuple[bool, str]:
        """
        Validates SQL safety:
        - Must be non-empty
        - Exactly one statement (multi-statement prohibited)
        - No destructive commands (DROP, TRUNCATE, ALTER, GRANT, etc.)
        - In 'read_only' mode: Only SELECT, SHOW, DESCRIBE, EXPLAIN allowed
        - In 'write_practice' mode: INSERT, UPDATE, DELETE allowed ONLY on practice_* tables
        """
        if not sql_query or not sql_query.strip():
            return False, "Query cannot be empty."

        cleaned = cls.strip_sql_comments(sql_query)
        if not cleaned:
            return False, "Query contains only comments or whitespace."

        # 1. Multi-statement check
        statements = cls.split_statements(cleaned)
        if len(statements) > 1:
            return False, "Multi-statement queries (separated by semicolons) are prohibited for safety. Please run one statement at a time."

        stmt = statements[0]
        upper_stmt = stmt.upper()

        # 2. Destructive command check
        for cmd in DISALLOWED_COMMANDS:
            if re.search(r'\b' + re.escape(cmd) + r'\b', upper_stmt):
                return False, f"Prohibited command '{cmd}': Schema alterations and destructive administrative operations are rejected for safety."

        stmt_type = cls.get_statement_type(stmt)

        # 3. Execution mode enforcement
        if execution_mode == 'read_only':
            allowed_read_verbs = {'SELECT', 'SHOW', 'DESCRIBE', 'DESC', 'EXPLAIN'}
            if stmt_type not in allowed_read_verbs:
                return False, f"Command '{stmt_type}' is not allowed in Read-Only mode. Switch to 'Practice Data Modification' mode for controlled INSERT/UPDATE/DELETE."
            return True, ""

        elif execution_mode == 'write_practice':
            allowed_write_verbs = {'SELECT', 'SHOW', 'DESCRIBE', 'DESC', 'EXPLAIN', 'INSERT', 'UPDATE', 'DELETE'}
            if stmt_type not in allowed_write_verbs:
                return False, f"Command '{stmt_type}' is prohibited. Only SELECT, INSERT, UPDATE, and DELETE are supported in Practice Mode."

            # If write operation, verify table whitelist
            if stmt_type in {'INSERT', 'UPDATE', 'DELETE'}:
                tables = cls.extract_table_names(stmt)
                if not tables:
                    return False, f"Could not determine target table for {stmt_type} operation."

                for t in tables:
                    if t in PROTECTED_CORE_TABLES or not t.startswith('practice_'):
                        return False, f"Security violation: Table '{t}' is a protected core application table. DML modifications are strictly restricted to practice tables ({', '.join(sorted(ALLOWED_PRACTICE_TABLES))})."

            return True, ""

        return False, f"Unrecognized execution mode '{execution_mode}'."

    @classmethod
    def apply_safety_limit(cls, sql: str, max_rows: int = 500) -> str:
        """Appends LIMIT max_rows if no LIMIT clause exists on a SELECT query."""
        stripped = cls.strip_sql_comments(sql).strip()
        stmt_type = cls.get_statement_type(stripped)
        if stmt_type == 'SELECT':
            # Check if query already has a LIMIT clause
            if not re.search(r'\bLIMIT\s+[0-9]+', stripped, re.IGNORECASE):
                # Ensure no trailing semicolon
                cleaned = stripped.rstrip(';').strip()
                return f"{cleaned} LIMIT {max_rows};"
        return sql
