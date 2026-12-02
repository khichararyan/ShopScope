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
    'practice_enrollments',
    'practice_audit_log'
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

# Core ShopScope triggers defined in triggers_and_views.sql that must never be dropped from production MySQL
PROTECTED_CORE_TRIGGERS = {
    'trg_after_product_price_update',
    'trg_after_order_item_insert',
    'trg_after_order_cancel_restore_stock',
    'trg_after_review_insert',
    'trg_after_review_delete'
}

# Core ShopScope analytical views
PROTECTED_CORE_VIEWS = {
    'vw_category_sales',
    'vw_product_analytics',
    'vw_monthly_order_trends',
    'vw_top_volatile_products'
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
        """Removes single-line and multi-line SQL comments while preserving string literals."""
        if not sql:
            return ""
        out = []
        i = 0
        n = len(sql)
        in_single = False
        in_double = False
        in_backtick = False
        escape = False

        while i < n:
            ch = sql[i]
            if escape:
                out.append(ch)
                escape = False
                i += 1
                continue
            if ch == '\\' and (in_single or in_double):
                out.append(ch)
                escape = True
                i += 1
                continue

            if ch == "'" and not in_double and not in_backtick:
                in_single = not in_single
                out.append(ch)
                i += 1
            elif ch == '"' and not in_single and not in_backtick:
                in_double = not in_double
                out.append(ch)
                i += 1
            elif ch == '`' and not in_single and not in_double:
                in_backtick = not in_backtick
                out.append(ch)
                i += 1
            elif not in_single and not in_double and not in_backtick:
                if sql[i:i+2] == '/*':
                    end_idx = sql.find('*/', i + 2)
                    if end_idx == -1:
                        break
                    out.append(' ')
                    i = end_idx + 2
                elif sql[i:i+2] == '--' and (i + 2 == n or sql[i+2] in ' \t\r\n'):
                    end_idx = sql.find('\n', i + 2)
                    if end_idx == -1:
                        break
                    out.append('\n')
                    i = end_idx + 1
                elif ch == '#':
                    end_idx = sql.find('\n', i + 1)
                    if end_idx == -1:
                        break
                    out.append('\n')
                    i = end_idx + 1
                else:
                    out.append(ch)
                    i += 1
            else:
                out.append(ch)
                i += 1

        return "".join(out).strip()

    @classmethod
    def split_statements(cls, sql: str) -> List[str]:
        """
        Splits SQL statements cleanly while respecting:
        - String literals ('...', "...", `...`)
        - MySQL DELIMITER directives (DELIMITER $$, DELIMITER //, DELIMITER ;)
        - Compound BEGIN ... END blocks inside CREATE TRIGGER / PROCEDURE / FUNCTION
        Returns a list of non-empty statement strings.
        """
        if not sql:
            return []

        statements = []
        current: List[str] = []
        active_delim = ';'
        in_single = False
        in_double = False
        in_backtick = False
        escape = False
        begin_depth = 0
        case_depth = 0

        i = 0
        n = len(sql)
        line_start = True

        while i < n:
            # Handle DELIMITER directive at the start of a line when not inside quotes
            if line_start and not in_single and not in_double and not in_backtick and begin_depth == 0:
                rest_line_match = re.match(r'[ \t]*DELIMITER[ \t]+(\S+)[^\n]*(?:\n|$)', sql[i:], re.IGNORECASE)
                if rest_line_match:
                    # Flush any pending statement before changing delimiter
                    pending = "".join(current).strip()
                    if pending:
                        statements.append(pending)
                        current = []
                    active_delim = rest_line_match.group(1)
                    i += len(rest_line_match.group(0))
                    line_start = True
                    continue

            ch = sql[i]

            if escape:
                current.append(ch)
                escape = False
                line_start = (ch == '\n')
                i += 1
                continue

            if ch == '\\' and (in_single or in_double):
                current.append(ch)
                escape = True
                line_start = False
                i += 1
                continue

            if ch == "'" and not in_double and not in_backtick:
                in_single = not in_single
                current.append(ch)
                line_start = False
                i += 1
                continue
            elif ch == '"' and not in_single and not in_backtick:
                in_double = not in_double
                current.append(ch)
                line_start = False
                i += 1
                continue
            elif ch == '`' and not in_single and not in_double:
                in_backtick = not in_backtick
                current.append(ch)
                line_start = False
                i += 1
                continue

            if not in_single and not in_double and not in_backtick:
                # Check custom delimiter match (e.g., $$ or //)
                if active_delim != ';' and sql[i:i + len(active_delim)] == active_delim:
                    stmt = "".join(current).strip()
                    if stmt:
                        statements.append(stmt)
                    current = []
                    begin_depth = 0
                    case_depth = 0
                    i += len(active_delim)
                    line_start = False
                    continue

                # Track BEGIN ... END compound block depth when delimiter is ';'
                if active_delim == ';':
                    is_word_start = (i == 0 or not (sql[i - 1].isalnum() or sql[i - 1] == '_'))
                    if is_word_start:
                        word_match = re.match(r'([A-Za-z_][A-Za-z0-9_]*)\b', sql[i:])
                        if word_match:
                            word = word_match.group(1).upper()
                            if word == 'BEGIN':
                                cur_upper = "".join(current).upper()
                                if begin_depth > 0 or re.search(r'\bCREATE\b.*\b(?:TRIGGER|PROCEDURE|FUNCTION|EVENT)\b', cur_upper, re.DOTALL):
                                    begin_depth += 1
                            elif word == 'CASE' and begin_depth > 0:
                                case_depth += 1
                            elif word == 'END' and begin_depth > 0:
                                after_pos = i + len(word_match.group(1))
                                after_match = re.match(r'\s+([A-Za-z_][A-Za-z0-9_]*)\b', sql[after_pos:])
                                next_kw = after_match.group(1).upper() if after_match else ''
                                if next_kw in {'IF', 'LOOP', 'WHILE', 'REPEAT'}:
                                    pass
                                elif next_kw == 'CASE':
                                    case_depth = max(0, case_depth - 1)
                                elif case_depth > 0:
                                    case_depth -= 1
                                else:
                                    begin_depth = max(0, begin_depth - 1)

                    if ch == ';' and begin_depth == 0:
                        stmt = "".join(current).strip()
                        if stmt:
                            statements.append(stmt)
                        current = []
                        case_depth = 0
                        i += 1
                        line_start = False
                        continue

            current.append(ch)
            if ch == '\n':
                line_start = True
            elif ch not in ' \t\r':
                line_start = False
            i += 1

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
    def get_ddl_target(cls, sql: str) -> Tuple[str, str]:
        """
        Inspects a CREATE or DROP statement and returns (object_type, object_name),
        where object_type is one of 'TABLE', 'VIEW', 'TRIGGER', 'INDEX', or ''.
        """
        stripped = cls.strip_sql_comments(sql).strip()
        # Trigger
        m_trg = re.match(
            r'^(?:CREATE|DROP)\s+(?:DEFINER\s*=\s*\S+\s+)?(?:OR\s+REPLACE\s+)?TRIGGER\s+(?:IF\s+(?:NOT\s+)?EXISTS\s+)?([`a-zA-Z0-9_]+)',
            stripped, re.IGNORECASE
        )
        if m_trg:
            return 'TRIGGER', m_trg.group(1).replace('`', '').strip().lower()

        # View
        m_view = re.match(
            r'^(?:CREATE|DROP)\s+(?:OR\s+REPLACE\s+)?(?:ALGORITHM\s*=\s*\S+\s+)?(?:DEFINER\s*=\s*\S+\s+)?(?:SQL\s+SECURITY\s+\S+\s+)?VIEW\s+(?:IF\s+(?:NOT\s+)?EXISTS\s+)?([`a-zA-Z0-9_]+)',
            stripped, re.IGNORECASE
        )
        if m_view:
            return 'VIEW', m_view.group(1).replace('`', '').strip().lower()

        # Table
        m_tbl = re.match(
            r'^(?:CREATE|DROP|ALTER|TRUNCATE)\s+(?:TEMPORARY\s+)?(?:TABLE\s+)?(?:IF\s+(?:NOT\s+)?EXISTS\s+)?([`a-zA-Z0-9_]+)',
            stripped, re.IGNORECASE
        )
        if m_tbl and re.search(r'\bTABLE\b|^TRUNCATE\b', stripped[:80], re.IGNORECASE):
            return 'TABLE', m_tbl.group(1).replace('`', '').strip().lower()

        # Index
        m_idx = re.match(
            r'^(?:CREATE|DROP)\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+(?:NOT\s+)?EXISTS\s+)?([`a-zA-Z0-9_]+)',
            stripped, re.IGNORECASE
        )
        if m_idx:
            return 'INDEX', m_idx.group(1).replace('`', '').strip().lower()

        return '', ''

    @classmethod
    def extract_trigger_tables(cls, stmt: str) -> Tuple[str, List[str]]:
        """
        Extracts (target_table_on, modified_tables_in_body) from a CREATE TRIGGER statement.
        """
        stripped = cls.strip_sql_comments(stmt)
        m_on = re.search(
            r'\b(?:BEFORE|AFTER|INSTEAD\s+OF)\s+(?:INSERT|UPDATE(?:\s+OF\s+[^;]+?)?|DELETE)\s+ON\s+([`a-zA-Z0-9_]+)',
            stripped, re.IGNORECASE
        )
        on_table = m_on.group(1).replace('`', '').strip().lower() if m_on else ''

        # Extract body after FOR EACH ROW (or after ON <table>)
        body_split = re.split(r'\bFOR\s+EACH\s+ROW\b', stripped, maxsplit=1, flags=re.IGNORECASE)
        body = body_split[1] if len(body_split) > 1 else stripped
        body_modified = cls.extract_write_target_tables(body)
        return on_table, body_modified

    @classmethod
    def extract_write_target_tables(cls, sql: str) -> List[str]:
        """Extracts only tables targeted for modification (INSERT INTO, UPDATE, DELETE FROM, REPLACE INTO)."""
        stripped = cls.strip_sql_comments(sql)
        patterns = [
            r'\bINSERT\s+(?:IGNORE\s+)?(?:INTO\s+)?([`a-zA-Z0-9_]+)',
            r'\bREPLACE\s+(?:INTO\s+)?([`a-zA-Z0-9_]+)',
            r'\bUPDATE\s+(?:IGNORE\s+)?([`a-zA-Z0-9_]+)',
            r'\bDELETE\s+FROM\s+([`a-zA-Z0-9_]+)'
        ]
        found = set()
        for p in patterns:
            matches = re.findall(p, stripped, re.IGNORECASE)
            for m in matches:
                clean_name = m.replace('`', '').strip().lower()
                if clean_name and clean_name not in {'or', 'into', 'from', 'set', 'values', 'select', 'where'}:
                    found.add(clean_name)
        return list(found)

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
    def validate_single_statement(
        cls,
        stmt: str,
        execution_mode: str = 'read_only',
        batch_created_tables: Optional[set] = None
    ) -> Tuple[bool, str]:
        """Validates safety of an individual SQL statement."""
        upper_stmt = stmt.upper().strip()
        stmt_type = cls.get_statement_type(stmt)
        extra_tables = batch_created_tables or set()

        # 1. Admin disallowed commands (GRANT, REVOKE, CREATE USER, etc.)
        for cmd in ADMIN_DISALLOWED:
            if re.search(r'\b' + re.escape(cmd) + r'\b', upper_stmt):
                return False, f"Prohibited command '{cmd}': Administrative security operations are rejected for safety."

        # 2. Read-only mode enforcement
        if execution_mode == 'read_only':
            # Block destructive DDL in read-only
            if re.search(r'\bDROP\b', upper_stmt):
                return False, "Prohibited command 'DROP': Schema alterations and destructive administrative operations are rejected for safety."
            if re.search(r'\bTRUNCATE\b', upper_stmt):
                return False, "Prohibited command 'TRUNCATE': Schema alterations and destructive administrative operations are rejected for safety."
            if re.search(r'\bALTER\b', upper_stmt):
                return False, "Prohibited command 'ALTER': Schema alterations and destructive administrative operations are rejected for safety."

            allowed_read_verbs = {'SELECT', 'SHOW', 'DESCRIBE', 'DESC', 'EXPLAIN'}
            if stmt_type not in allowed_read_verbs:
                return False, f"Command '{stmt_type}' is not allowed in Read-Only mode. Switch to 'Auto-Execute' or 'Practice Data Modification' mode for DDL, Views, Triggers, or DML."
            return True, ""

        # 3. Write practice / auto mode enforcement
        elif execution_mode in {'write_practice', 'auto'}:
            allowed_verbs = {
                'SELECT', 'SHOW', 'DESCRIBE', 'DESC', 'EXPLAIN',
                'INSERT', 'UPDATE', 'DELETE',
                'CREATE', 'DROP', 'ALTER', 'TRUNCATE'
            }
            if stmt_type not in allowed_verbs:
                return False, f"Command '{stmt_type}' is prohibited. Only standard SQL DDL, Views, Triggers, and DML operations are supported."

            # DROP / TRUNCATE checks
            if stmt_type in {'DROP', 'TRUNCATE'}:
                obj_type, obj_name = cls.get_ddl_target(stmt)
                if obj_type == 'TRIGGER':
                    if obj_name in PROTECTED_CORE_TRIGGERS:
                        return False, f"Prohibited command 'DROP TRIGGER': Trigger '{obj_name}' is a protected core application trigger."
                    return True, ""
                if obj_type == 'VIEW':
                    if obj_name in PROTECTED_CORE_VIEWS:
                        return False, f"Prohibited command 'DROP VIEW': View '{obj_name}' is a protected core analytical view."
                    return True, ""

                tables = cls.extract_table_names(stmt)
                for t in tables:
                    if t in PROTECTED_CORE_TABLES:
                        return False, f"Prohibited command '{stmt_type}': Table '{t}' is a protected core application table and cannot be dropped or truncated."
                if execution_mode == 'write_practice' and stmt_type == 'TRUNCATE':
                    for t in tables:
                        if t in PROTECTED_CORE_TABLES or (not t.startswith('practice_') and t not in _USER_CREATED_TABLES and t not in extra_tables):
                            return False, "Prohibited command 'TRUNCATE': Schema alterations and destructive administrative operations are rejected for safety."

            # DML check for core table protection
            if stmt_type in {'INSERT', 'UPDATE', 'DELETE'}:
                tables = cls.extract_write_target_tables(stmt)
                if not tables:
                    return False, f"Could not determine target table for {stmt_type} operation."

                for t in tables:
                    if t in PROTECTED_CORE_TABLES:
                        return False, f"Security violation: Table '{t}' is a protected core application table. DML modifications are strictly restricted to practice tables ({', '.join(sorted(ALLOWED_PRACTICE_TABLES))})."
                    if execution_mode == 'write_practice' and not t.startswith('practice_') and t not in _USER_CREATED_TABLES and t not in extra_tables:
                        return False, f"Security violation: Table '{t}' is not an authorized practice or custom table. DML modifications are strictly restricted to practice tables ({', '.join(sorted(ALLOWED_PRACTICE_TABLES))})."

            # DDL CREATE checks (TABLE, VIEW, TRIGGER, INDEX)
            if stmt_type == 'CREATE':
                obj_type, obj_name = cls.get_ddl_target(stmt)
                if obj_type == 'VIEW':
                    if obj_name in PROTECTED_CORE_TABLES or obj_name in PROTECTED_CORE_VIEWS:
                        return False, f"Cannot create view '{obj_name}': Name conflicts with a protected core table or view."
                    # Views are read-only projections; ensure no write verbs inside view definition
                    if re.search(r'\b(?:INSERT|UPDATE|DELETE|DROP|TRUNCATE)\b', upper_stmt):
                        return False, "View definitions may only contain SELECT queries."
                    return True, ""

                if obj_type == 'TRIGGER':
                    if obj_name in PROTECTED_CORE_TRIGGERS:
                        return False, f"Cannot overwrite protected core trigger '{obj_name}'."
                    on_table, body_modified = cls.extract_trigger_tables(stmt)
                    if not on_table:
                        return False, "Could not identify target table in CREATE TRIGGER statement (expected 'ON <table_name>')."
                    if on_table in PROTECTED_CORE_TABLES:
                        return False, f"Security violation: Triggers cannot be attached to protected core table '{on_table}'. Use a practice_* or custom table instead."
                    for bt in body_modified:
                        if bt in PROTECTED_CORE_TABLES:
                            return False, f"Security violation: Trigger body cannot modify protected core table '{bt}'. Write to a practice_* or custom audit table instead."
                    return True, ""

                # Default CREATE TABLE / INDEX protection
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
        - In 'auto' or 'write_practice' mode: Single or multi-statement batches allowed (CREATE, VIEW, TRIGGER, INSERT, UPDATE, etc.)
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

        # Validate each individual statement, tracking tables created earlier in the same batch
        batch_created_tables = set()
        for s in statements:
            ok, err = cls.validate_single_statement(s, execution_mode, batch_created_tables=batch_created_tables)
            if not ok:
                return False, err
            if cls.get_statement_type(s) == 'CREATE':
                obj_type, obj_name = cls.get_ddl_target(s)
                if obj_type == 'TABLE' and obj_name:
                    batch_created_tables.add(obj_name)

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
