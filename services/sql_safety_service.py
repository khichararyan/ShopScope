"""
ShopScope SQL Safety and Query Analysis Service
Provides deep parsing, multi-statement rejection, DDL protection,
read-only enforcement, and practice-table write fencing for Database Lab.
"""
import re
import time
from typing import Dict, Any, Tuple, List, Optional

# Administrative commands completely prohibited in SQL Lab
ADMIN_DISALLOWED = {
    'GRANT', 'REVOKE', 'CREATE USER', 'DROP USER', 'FLUSH', 'SHUTDOWN',
    'INTO OUTFILE', 'INTO DUMPFILE', 'LOAD DATA', 'LOAD_FILE'
}

# Tables where INSERT, UPDATE, and DELETE are pre-seeded practice tables
ALLOWED_PRACTICE_TABLES = {
    'practice_departments',
    'practice_employees',
    'practice_projects',
    'practice_students',
    'practice_courses',
    'practice_enrollments'
}

# Protected ShopScope core production tables where writes/drops/truncates are NEVER allowed via SQL Lab
PROTECTED_CORE_TABLES = {
    'customers', 'products', 'categories', 'subcategories',
    'orders', 'order_items', 'retailers', 'retailer_products',
    'price_history', 'reviews', 'cart', 'cart_items',
    'analysis_history', 'price_alerts', 'notifications',
    'retailer_price_history', 'exchange_rates', 'analytics_snapshots',
    'auth_otps', 'currency_cache'
}

# In-memory registry of custom tables created by users during this session
_USER_CREATED_TABLES = set()


class SqlSafetyService:
    """Validates and enforces strict guardrails on user-submitted SQL in the Database Lab."""

    @classmethod
    def register_user_table(cls, table_name: str):
        """Registers a user-created table into the permitted writable set."""
        if table_name and isinstance(table_name, str):
            clean = table_name.strip().lower().replace('`', '')
            if clean and clean not in PROTECTED_CORE_TABLES:
                _USER_CREATED_TABLES.add(clean)

    @classmethod
    def unregister_user_table(cls, table_name: str):
        """Unregisters a table after it has been dropped."""
        if table_name and isinstance(table_name, str):
            clean = table_name.strip().lower().replace('`', '')
            _USER_CREATED_TABLES.discard(clean)

    @classmethod
    def get_user_created_tables(cls) -> set:
        """Returns the set of custom tables created during this session."""
        return set(_USER_CREATED_TABLES)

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
        """Returns the primary SQL command verb in uppercase (SELECT, INSERT, UPDATE, CREATE, etc.)."""
        stripped = cls.strip_sql_comments(sql).strip()
        tokens = stripped.split()
        if not tokens:
            return ""
        verb = tokens[0].upper()
        if verb == 'WITH':
            return 'SELECT'
        return verb

    @classmethod
    def extract_table_names(cls, sql: str) -> List[str]:
        """Extracts table names mentioned in FROM, JOIN, INTO, UPDATE, CREATE TABLE, DROP TABLE, etc."""
        stripped = cls.strip_sql_comments(sql)
        patterns = [
            r'\bFROM\s+([`a-zA-Z0-9_]+)',
            r'\bJOIN\s+([`a-zA-Z0-9_]+)',
            r'\bINTO\s+([`a-zA-Z0-9_]+)',
            r'\bUPDATE\s+([`a-zA-Z0-9_]+)',
            r'\bTABLE\s+(?:IF\s+EXISTS\s+|IF\s+NOT\s+EXISTS\s+)?([`a-zA-Z0-9_]+)',
            r'\bTRUNCATE\s+(?:TABLE\s+)?([`a-zA-Z0-9_]+)'
        ]
        found = set()
        for p in patterns:
            matches = re.findall(p, stripped, re.IGNORECASE)
            for m in matches:
                clean_name = m.replace('`', '').strip().lower()
                if clean_name and clean_name not in {'if', 'exists', 'not', 'select', 'where'}:
                    found.add(clean_name)
        return list(found)

    @classmethod
    def is_table_allowed_for_write(cls, table_name: str) -> bool:
        """Checks if a table is a practice table or user-created table (not a protected core table)."""
        clean = table_name.strip().lower().replace('`', '')
        if clean in PROTECTED_CORE_TABLES:
            return False
        if clean.startswith('practice_') or clean in ALLOWED_PRACTICE_TABLES or clean in _USER_CREATED_TABLES:
            return True
        # Allow any custom non-core table
        return True

    @classmethod
    def validate_single_statement(cls, stmt: str, execution_mode: str = 'read_only') -> Tuple[bool, str]:
        """Validates safety of an individual SQL statement."""
        upper_stmt = stmt.upper().strip()
        stmt_type = cls.get_statement_type(stmt)

        # 1. Admin disallowed commands (GRANT, REVOKE, CREATE USER, etc.)
        for cmd in ADMIN_DISALLOWED:
            if re.search(r'\b' + re.escape(cmd) + r'\b', upper_stmt):
                return False, f"Prohibited command '{cmd}': Administrative security operations are rejected for safety."

        # 2. Read-only mode enforcement
        if execution_mode == 'read_only':
            # Block destructive DDL in read-only
            if 'DROP' in upper_stmt:
                return False, "Prohibited command 'DROP': Schema alterations and destructive administrative operations are rejected for safety."
            if 'TRUNCATE' in upper_stmt:
                return False, "Prohibited command 'TRUNCATE': Schema alterations and destructive administrative operations are rejected for safety."
            if 'ALTER' in upper_stmt:
                return False, "Prohibited command 'ALTER': Schema alterations and destructive administrative operations are rejected for safety."

            allowed_read_verbs = {'SELECT', 'SHOW', 'DESCRIBE', 'DESC', 'EXPLAIN'}
            if stmt_type not in allowed_read_verbs:
                return False, f"Command '{stmt_type}' is not allowed in Read-Only mode. Switch to 'Practice Data Modification' mode for controlled INSERT/UPDATE/DELETE."
            return True, ""

        # 3. Write practice / auto mode enforcement
        elif execution_mode in {'write_practice', 'auto'}:
            # Prohibit dropping or truncating protected core tables
            if stmt_type in {'DROP', 'TRUNCATE'}:
                tables = cls.extract_table_names(stmt)
                for t in tables:
                    if t in PROTECTED_CORE_TABLES:
                        return False, f"Prohibited command '{stmt_type}': Table '{t}' is a protected core application table and cannot be dropped or truncated."
                # In write_practice mode, if DROP or TRUNCATE is attempted on practice tables or core tables:
                if execution_mode == 'write_practice':
                    for t in tables:
                        if t in PROTECTED_CORE_TABLES:
                            return False, f"Prohibited command '{stmt_type}': Table '{t}' is a protected core application table."
                    # If TRUNCATE is run in write_practice on a core table, block it with standard message
                    if 'TRUNCATE' in upper_stmt:
                        for t in tables:
                            if t in PROTECTED_CORE_TABLES or not t.startswith('practice_'):
                                return False, f"Prohibited command 'TRUNCATE': Schema alterations and destructive administrative operations are rejected for safety."

            allowed_verbs = {
                'SELECT', 'SHOW', 'DESCRIBE', 'DESC', 'EXPLAIN',
                'INSERT', 'UPDATE', 'DELETE',
                'CREATE', 'DROP', 'ALTER', 'TRUNCATE'
            }
            if stmt_type not in allowed_verbs:
                return False, f"Command '{stmt_type}' is prohibited. Only standard SQL DDL and DML operations are supported."

            # DML check for core table protection
            if stmt_type in {'INSERT', 'UPDATE', 'DELETE'}:
                tables = cls.extract_table_names(stmt)
                if not tables:
                    return False, f"Could not determine target table for {stmt_type} operation."

                for t in tables:
                    if t in PROTECTED_CORE_TABLES:
                        return False, f"Security violation: Table '{t}' is a protected core application table. DML modifications are strictly restricted to practice tables ({', '.join(sorted(ALLOWED_PRACTICE_TABLES))})."
                    if execution_mode == 'write_practice' and not t.startswith('practice_') and t not in _USER_CREATED_TABLES:
                        return False, f"Security violation: Table '{t}' is not an authorized practice or custom table. DML modifications are strictly restricted to practice tables ({', '.join(sorted(ALLOWED_PRACTICE_TABLES))})."

            # DDL CREATE TABLE check: Prevent creating a table with a core table name
            if stmt_type == 'CREATE':
                tables = cls.extract_table_names(stmt)
                for t in tables:
                    if t in PROTECTED_CORE_TABLES:
                        return False, f"Cannot create table '{t}': '{t}' is a protected core table name."

            return True, ""

        return False, f"Unrecognized execution mode '{execution_mode}'."

    @classmethod
    def validate_query(cls, sql_query: str, execution_mode: str = 'read_only') -> Tuple[bool, str]:
        """
        Validates SQL safety:
        - Must be non-empty
        - In 'read_only' mode: Exactly one statement, SELECT/SHOW/DESCRIBE/EXPLAIN only.
        - In 'auto' or 'write_practice' mode: Single or multi-statement batches allowed (CREATE, INSERT, UPDATE, etc.)
          provided all statements pass individual safety checks and do not harm core tables.
        """
        if not sql_query or not sql_query.strip():
            return False, "Query cannot be empty."

        cleaned = cls.strip_sql_comments(sql_query)
        if not cleaned:
            return False, "Query contains only comments or whitespace."

        statements = cls.split_statements(cleaned)
        if not statements:
            return False, "Query contains no executable statements."

        # In read_only mode: strictly single statement
        if execution_mode == 'read_only' and len(statements) > 1:
            return False, "Multi-statement queries (separated by semicolons) are prohibited for safety. Please run one statement at a time."

        # Validate each individual statement
        for s in statements:
            ok, err = cls.validate_single_statement(s, execution_mode)
            if not ok:
                return False, err

        return True, ""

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
