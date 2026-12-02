"""
ShopScope Practice Database & Query Execution Engine
Manages dedicated academic DBMS practice tables, schema inspection,
and dual-mode MySQL + SQLite showcase query execution for Database Lab.
"""
import os
import re
import sqlite3
import time
from decimal import Decimal
from datetime import datetime, date as dt_date, time as dt_time
from typing import Dict, Any, List, Optional, Tuple
from database.db import get_db_cursor
from services.sql_safety_service import (
    SqlSafetyService, ALLOWED_PRACTICE_TABLES, PROTECTED_CORE_TABLES
)

# Global in-memory audit log buffer for fast display and offline showcase mode
_QUERY_HISTORY_BUFFER: List[Dict[str, Any]] = []

# Persistent SQLite in-memory demo connection for serverless/offline environments
_SQLITE_DEMO_CONN: Optional[sqlite3.Connection] = None

PRACTICE_TABLES_SCHEMA = {
    'practice_departments': {
        'description': 'Academic & Corporate Departments for JOIN and Aggregation exercises',
        'columns': [
            {'name': 'dept_id', 'type': 'INT', 'key': 'PRI', 'null': 'NO', 'extra': 'AUTO_INCREMENT'},
            {'name': 'dept_name', 'type': 'VARCHAR(100)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'location', 'type': 'VARCHAR(100)', 'key': '', 'null': 'YES', 'extra': ''},
            {'name': 'budget', 'type': 'DECIMAL(12,2)', 'key': '', 'null': 'NO', 'extra': 'DEFAULT 0.00'}
        ],
        'sample_rows': [
            (1, 'Computer Science', 'Tech Tower 4th Floor', 2500000.00),
            (2, 'Information Technology', 'Science Block 2nd Floor', 1800000.00),
            (3, 'Data Science & AI', 'Innovation Center', 3200000.00),
            (4, 'Electronics & Comm.', 'Old Campus Ground Floor', 1500000.00),
            (5, 'Business Analytics', 'Management Wing', 1200000.00)
        ]
    },
    'practice_employees': {
        'description': 'Faculty & Staff directory with Foreign Key to practice_departments',
        'columns': [
            {'name': 'emp_id', 'type': 'INT', 'key': 'PRI', 'null': 'NO', 'extra': 'AUTO_INCREMENT'},
            {'name': 'first_name', 'type': 'VARCHAR(50)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'last_name', 'type': 'VARCHAR(50)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'email', 'type': 'VARCHAR(100)', 'key': 'UNI', 'null': 'NO', 'extra': ''},
            {'name': 'hire_date', 'type': 'DATE', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'salary', 'type': 'DECIMAL(10,2)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'dept_id', 'type': 'INT', 'key': 'MUL', 'null': 'YES', 'extra': 'FK -> practice_departments(dept_id)'}
        ],
        'sample_rows': [
            (101, 'Aditya', 'Sharma', 'aditya.sharma@college.edu', '2021-06-15', 85000.00, 1),
            (102, 'Priya', 'Nair', 'priya.nair@college.edu', '2022-01-10', 92000.00, 3),
            (103, 'Rohan', 'Verma', 'rohan.verma@college.edu', '2020-08-20', 78000.00, 1),
            (104, 'Sneha', 'Patel', 'sneha.patel@college.edu', '2023-03-01', 65000.00, 2),
            (105, 'Vikram', 'Mehta', 'vikram.mehta@college.edu', '2019-11-12', 110000.00, 4),
            (106, 'Ananya', 'Iyer', 'ananya.iyer@college.edu', '2022-09-05', 72000.00, 5),
            (107, 'Karan', 'Kapoor', 'karan.kapoor@college.edu', '2024-02-15', 58000.00, 2)
        ]
    },
    'practice_projects': {
        'description': 'Departmental research and development project grants',
        'columns': [
            {'name': 'project_id', 'type': 'INT', 'key': 'PRI', 'null': 'NO', 'extra': 'AUTO_INCREMENT'},
            {'name': 'project_name', 'type': 'VARCHAR(150)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'dept_id', 'type': 'INT', 'key': 'MUL', 'null': 'NO', 'extra': 'FK -> practice_departments(dept_id)'},
            {'name': 'start_date', 'type': 'DATE', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'budget', 'type': 'DECIMAL(12,2)', 'key': '', 'null': 'NO', 'extra': ''}
        ],
        'sample_rows': [
            (201, 'Autonomous Drone Navigation System', 1, '2023-01-15', 450000.00),
            (202, 'Healthcare Predictive Analytics', 3, '2023-04-10', 800000.00),
            (203, 'Smart Grid Energy Monitor', 4, '2023-07-01', 350000.00),
            (204, 'E-Commerce Recommendation Engine', 1, '2024-02-01', 500000.00),
            (205, 'Financial Risk Simulation Engine', 5, '2023-09-15', 600000.00)
        ]
    },
    'practice_students': {
        'description': 'Student academic records for nested queries and GROUP BY exercises',
        'columns': [
            {'name': 'student_id', 'type': 'INT', 'key': 'PRI', 'null': 'NO', 'extra': 'AUTO_INCREMENT'},
            {'name': 'full_name', 'type': 'VARCHAR(100)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'email', 'type': 'VARCHAR(100)', 'key': 'UNI', 'null': 'NO', 'extra': ''},
            {'name': 'major', 'type': 'VARCHAR(100)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'gpa', 'type': 'DECIMAL(3,2)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'enrollment_year', 'type': 'INT', 'key': '', 'null': 'NO', 'extra': ''}
        ],
        'sample_rows': [
            (501, 'Aarav Gupta', 'aarav.g@univ.edu', 'Computer Science', 3.85, 2023),
            (502, 'Diya Sen', 'diya.s@univ.edu', 'Data Science', 3.92, 2022),
            (503, 'Kabir Malhotra', 'kabir.m@univ.edu', 'Information Technology', 3.45, 2023),
            (504, 'Isha Singhania', 'isha.s@univ.edu', 'Computer Science', 3.70, 2021),
            (505, 'Aryan Khichar', 'aryan.k@univ.edu', 'Data Science', 3.96, 2022),
            (506, 'Riya Deshmukh', 'riya.d@univ.edu', 'Electronics', 3.52, 2023),
            (507, 'Tanmay Joshi', 'tanmay.j@univ.edu', 'Computer Science', 3.20, 2024)
        ]
    },
    'practice_courses': {
        'description': 'Course catalog with credit hours and offering department',
        'columns': [
            {'name': 'course_id', 'type': 'INT', 'key': 'PRI', 'null': 'NO', 'extra': 'AUTO_INCREMENT'},
            {'name': 'course_code', 'type': 'VARCHAR(20)', 'key': 'UNI', 'null': 'NO', 'extra': ''},
            {'name': 'course_name', 'type': 'VARCHAR(100)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'credits', 'type': 'INT', 'key': '', 'null': 'NO', 'extra': 'DEFAULT 3'},
            {'name': 'dept_name', 'type': 'VARCHAR(100)', 'key': '', 'null': 'NO', 'extra': ''}
        ],
        'sample_rows': [
            (301, 'CS301', 'Database Management Systems', 4, 'Computer Science'),
            (302, 'CS302', 'Operating Systems & Concurrency', 4, 'Computer Science'),
            (303, 'DS201', 'Machine Learning Foundations', 4, 'Data Science & AI'),
            (304, 'IT105', 'Web Application Engineering', 3, 'Information Technology'),
            (305, 'EC204', 'Microprocessor Architecture', 4, 'Electronics & Comm.'),
            (306, 'BA401', 'Predictive Business Modeling', 3, 'Business Analytics')
        ]
    },
    'practice_enrollments': {
        'description': 'Student-to-Course associative enrollment table with semester grades',
        'columns': [
            {'name': 'enrollment_id', 'type': 'INT', 'key': 'PRI', 'null': 'NO', 'extra': 'AUTO_INCREMENT'},
            {'name': 'student_id', 'type': 'INT', 'key': 'MUL', 'null': 'NO', 'extra': 'FK -> practice_students(student_id)'},
            {'name': 'course_id', 'type': 'INT', 'key': 'MUL', 'null': 'NO', 'extra': 'FK -> practice_courses(course_id)'},
            {'name': 'semester', 'type': 'VARCHAR(20)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'grade', 'type': 'VARCHAR(5)', 'key': '', 'null': 'YES', 'extra': ''}
        ],
        'sample_rows': [
            (1, 501, 301, 'Fall 2024', 'A'),
            (2, 501, 302, 'Fall 2024', 'A-'),
            (3, 502, 301, 'Fall 2024', 'A'),
            (4, 502, 303, 'Fall 2024', 'A+'),
            (5, 503, 304, 'Spring 2024', 'B+'),
            (6, 504, 301, 'Fall 2024', 'B'),
            (7, 505, 301, 'Fall 2024', 'A+'),
            (8, 505, 303, 'Fall 2024', 'A+'),
            (9, 506, 305, 'Spring 2024', 'A-'),
            (10, 507, 301, 'Fall 2024', 'B-')
        ]
    },
    'practice_audit_log': {
        'description': 'Audit trail populated automatically by Database Triggers on practice tables',
        'columns': [
            {'name': 'log_id', 'type': 'INT', 'key': 'PRI', 'null': 'NO', 'extra': 'AUTO_INCREMENT'},
            {'name': 'table_name', 'type': 'VARCHAR(64)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'action_type', 'type': 'VARCHAR(30)', 'key': '', 'null': 'NO', 'extra': ''},
            {'name': 'record_ref', 'type': 'VARCHAR(100)', 'key': '', 'null': 'YES', 'extra': ''},
            {'name': 'details', 'type': 'VARCHAR(255)', 'key': '', 'null': 'YES', 'extra': ''},
            {'name': 'logged_at', 'type': 'DATETIME', 'key': '', 'null': 'YES', 'extra': 'DEFAULT CURRENT_TIMESTAMP'}
        ],
        'sample_rows': [
            (1, 'practice_employees', 'SYSTEM_INIT', 'emp_id=101..107', 'Initial 7 faculty records seeded for Trigger Lab', '2026-11-10 09:00:00')
        ]
    }
}


def clean_mysql_for_sqlite(sql: str) -> str:
    """Translates MySQL DDL/DML syntax to SQLite compatible syntax for sandbox fallback."""
    if not sql:
        return ""
    cleaned = sql
    cleaned = re.sub(r'\bINT(?:EGER)?\s+(?:NOT\s+NULL\s+)?AUTO_INCREMENT\s+PRIMARY\s+KEY\b', 'INTEGER PRIMARY KEY AUTOINCREMENT', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\bBIGINT\s+(?:NOT\s+NULL\s+)?AUTO_INCREMENT\s+PRIMARY\s+KEY\b', 'INTEGER PRIMARY KEY AUTOINCREMENT', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\bINT(?:EGER)?\s+PRIMARY\s+KEY\s+AUTO_INCREMENT\b', 'INTEGER PRIMARY KEY AUTOINCREMENT', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\bBIGINT\s+PRIMARY\s+KEY\s+AUTO_INCREMENT\b', 'INTEGER PRIMARY KEY AUTOINCREMENT', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\bAUTO_INCREMENT\b', 'AUTOINCREMENT', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\bENGINE\s*=\s*[A-Za-z0-9_]+\b', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\b(?:DEFAULT\s+)?(?:CHARSET|CHARACTER\s+SET)\s*=?\s*[A-Za-z0-9_]+\b', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\bCOLLATE\s*=?\s*[A-Za-z0-9_]+\b', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\bON\s+UPDATE\s+CURRENT_TIMESTAMP\b', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\bUNSIGNED\b', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bCOMMENT\s+'[^']*'", '', cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def _translate_mysql_trigger_to_sqlite(stmt: str) -> List[str]:
    """
    Translates standard MySQL CREATE TRIGGER statements into SQLite-compatible DDL.
    Handles DEFINER, OR REPLACE, @session variables, wrapping IF ... THEN ... END IF,
    SIGNAL SQLSTATE validation errors, and BEFORE INSERT/UPDATE SET NEW.col = ...
    """
    cleaned = re.sub(r'\bDEFINER\s*=\s*\S+\s+', '', stmt, flags=re.IGNORECASE).strip()

    pre_stmts: List[str] = []
    # Support CREATE OR REPLACE TRIGGER syntax in SQLite
    m_or_rep = re.match(
        r'^CREATE\s+OR\s+REPLACE\s+TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?([`a-zA-Z0-9_]+)',
        cleaned, flags=re.IGNORECASE
    )
    if m_or_rep:
        trg_name = m_or_rep.group(1).replace('`', '')
        pre_stmts.append(f"DROP TRIGGER IF EXISTS `{trg_name}`;")
        cleaned = re.sub(r'^CREATE\s+OR\s+REPLACE\s+TRIGGER', 'CREATE TRIGGER', cleaned, count=1, flags=re.IGNORECASE)

    # Replace MySQL session variables (@var) with NULL so COALESCE(@var, 'default') works cleanly
    cleaned = re.sub(r'(?<![\w\'"])@[A-Za-z_][A-Za-z0-9_]*', 'NULL', cleaned)

    # Split trigger header and body around BEGIN ... END
    m_full = re.match(
        r'^(CREATE\s+TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?[`a-zA-Z0-9_]+\s+(BEFORE|AFTER)\s+(INSERT|UPDATE(?:\s+OF\s+[^;]+?)?|DELETE)\s+ON\s+([`a-zA-Z0-9_]+)\s+FOR\s+EACH\s+ROW)\s+BEGIN\s+(.*?)\s+END\s*;?\s*$',
        cleaned, flags=re.IGNORECASE | re.DOTALL
    )
    if not m_full:
        # Single-statement trigger (no BEGIN ... END) or custom WHEN clause already
        # Handle inline SIGNAL SQLSTATE if present
        cleaned = re.sub(
            r"SIGNAL\s+SQLSTATE\s+'[^']+'\s+SET\s+MESSAGE_TEXT\s*=\s*('[^']*'|\"[^\"]*\")",
            r"SELECT RAISE(ABORT, \1)",
            cleaned, flags=re.IGNORECASE
        )
        return pre_stmts + [clean_mysql_for_sqlite(cleaned)]

    header = m_full.group(1)
    timing = m_full.group(2).upper()
    event = m_full.group(3).upper()
    on_table = m_full.group(4).replace('`', '').strip()
    body = m_full.group(5).strip()

    # Translate MySQL SIGNAL SQLSTATE inside body to SQLite RAISE(ABORT, ...)
    body = re.sub(
        r"SIGNAL\s+SQLSTATE\s+'[^']+'\s+SET\s+MESSAGE_TEXT\s*=\s*('[^']*'|\"[^\"]*\")",
        r"SELECT RAISE(ABORT, \1)",
        body, flags=re.IGNORECASE
    )

    when_clause = ""
    # Check if body is wrapped in IF <condition> THEN <inner_stmts> END IF;
    m_if = re.match(
        r'^\s*IF\s+(.+?)\s+THEN\s+(.*?)\s+END\s+IF\s*;?\s*$',
        body, flags=re.IGNORECASE | re.DOTALL
    )
    if m_if and not re.search(r'\b(?:ELSE|ELSEIF)\b', m_if.group(2), flags=re.IGNORECASE):
        when_clause = f" WHEN ({m_if.group(1).strip()})"
        body = m_if.group(2).strip()

    # Handle BEFORE INSERT/UPDATE SET NEW.col = expr; (SQLite doesn't allow assigning NEW.col)
    if timing == 'BEFORE' and re.search(r'\bSET\s+NEW\.[a-zA-Z0-9_]+\s*=', body, flags=re.IGNORECASE):
        assignments = re.findall(r'\bSET\s+NEW\.([a-zA-Z0-9_]+)\s*=\s*([^;]+);?', body, flags=re.IGNORECASE)
        remaining = re.sub(r'\bSET\s+NEW\.([a-zA-Z0-9_]+)\s*=\s*([^;]+);?', '', body, flags=re.IGNORECASE).strip()
        if assignments and not remaining:
            set_sql = ", ".join([f"`{col}` = {expr.strip()}" for col, expr in assignments])
            header = re.sub(r'\bBEFORE\b', 'AFTER', header, count=1, flags=re.IGNORECASE)
            body = f"UPDATE `{on_table}` SET {set_sql} WHERE rowid = NEW.rowid;"

    if not body.endswith(';'):
        body += ';'

    sqlite_trigger = f"{header}{when_clause}\nBEGIN\n  {clean_mysql_for_sqlite(body)}\nEND;"
    return pre_stmts + [sqlite_trigger]


def _prepare_sqlite_statements(stmt: str) -> Tuple[List[str], str]:
    """
    Translates a single validated MySQL-dialect statement into one or more SQLite
    statements plus its effective result-set statement type ('SELECT', 'PRAGMA', or original).
    """
    raw = stmt.strip().rstrip(';').strip()
    upper = raw.upper()

    # 1. SHOW / DESCRIBE commands -> sqlite_master / PRAGMA equivalents
    if re.match(r'^SHOW\s+TRIGGERS\b', upper):
        return [
            "SELECT name AS Trigger_name, tbl_name AS Table_name, sql AS Statement "
            "FROM sqlite_master WHERE type = 'trigger' ORDER BY tbl_name, name;"
        ], 'SHOW'

    if re.match(r'^SHOW\s+VIEWS\b', upper) or re.match(r"^SHOW\s+FULL\s+TABLES\b.*Table_type\s*=\s*['\"]VIEW['\"]", raw, re.IGNORECASE):
        return [
            "SELECT name AS View_name, sql AS Definition "
            "FROM sqlite_master WHERE type = 'view' ORDER BY name;"
        ], 'SHOW'

    if re.match(r'^SHOW\s+FULL\s+TABLES\b', upper):
        return [
            "SELECT name AS Table_name, CASE WHEN type = 'view' THEN 'VIEW' ELSE 'BASE TABLE' END AS Table_type "
            "FROM sqlite_master WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' ORDER BY type, name;"
        ], 'SHOW'

    if re.match(r'^SHOW\s+TABLES\b', upper):
        return [
            "SELECT name AS Tables_in_shopscope FROM sqlite_master "
            "WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' ORDER BY type, name;"
        ], 'SHOW'

    m_show_create = re.match(r'^SHOW\s+CREATE\s+(VIEW|TRIGGER|TABLE)\s+([`a-zA-Z0-9_]+)', raw, re.IGNORECASE)
    if m_show_create:
        obj_kind = m_show_create.group(1).lower()
        obj_name = m_show_create.group(2).replace('`', '').strip()
        return [
            f"SELECT name AS Object_name, type AS Object_type, tbl_name AS Target_table, sql AS Create_Statement "
            f"FROM sqlite_master WHERE type = '{obj_kind}' AND LOWER(name) = LOWER('{obj_name}');"
        ], 'SHOW'

    m_desc = re.match(r'^(?:DESCRIBE|DESC|SHOW\s+COLUMNS\s+FROM)\s+([`a-zA-Z0-9_]+)', raw, re.IGNORECASE)
    if m_desc:
        tbl = m_desc.group(1).replace('`', '').strip()
        return [f"PRAGMA table_info(`{tbl}`);"], 'DESCRIBE'

    # 2. CREATE OR REPLACE VIEW -> DROP VIEW IF EXISTS + CREATE VIEW
    m_view = re.match(
        r'^CREATE\s+(?:OR\s+REPLACE\s+)?(?:ALGORITHM\s*=\s*\S+\s+)?(?:DEFINER\s*=\s*\S+\s+)?(?:SQL\s+SECURITY\s+\S+\s+)?VIEW\s+(?:IF\s+NOT\s+EXISTS\s+)?([`a-zA-Z0-9_]+)\s+AS\s+(.+)$',
        raw, flags=re.IGNORECASE | re.DOTALL
    )
    if m_view:
        view_name = m_view.group(1).replace('`', '').strip()
        select_body = clean_mysql_for_sqlite(m_view.group(2).strip())
        has_or_replace = bool(re.match(r'^CREATE\s+OR\s+REPLACE\b', raw, re.IGNORECASE))
        if has_or_replace:
            return [
                f"DROP VIEW IF EXISTS `{view_name}`;",
                f"CREATE VIEW `{view_name}` AS {select_body};"
            ], 'CREATE'
        has_if_not_exists = bool(re.search(r'\bVIEW\s+IF\s+NOT\s+EXISTS\b', raw, re.IGNORECASE))
        ine = "IF NOT EXISTS " if has_if_not_exists else ""
        return [f"CREATE VIEW {ine}`{view_name}` AS {select_body};"], 'CREATE'

    # 3. CREATE TRIGGER -> SQLite trigger translation
    if re.match(r'^CREATE\s+(?:DEFINER\s*=\s*\S+\s+)?(?:OR\s+REPLACE\s+)?TRIGGER\b', raw, re.IGNORECASE):
        return _translate_mysql_trigger_to_sqlite(raw), 'CREATE'

    # 4. Default cleaned statement
    stmt_type = SqlSafetyService.get_statement_type(stmt)
    return [clean_mysql_for_sqlite(stmt)], stmt_type


def _mysql_date_format(dt_val: Any, fmt: str) -> Optional[str]:
    """Minimal MySQL DATE_FORMAT compatibility helper for SQLite."""
    if dt_val is None:
        return None
    s = str(dt_val).strip()
    dt_obj = None
    for parser in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%Y-%m-%dT%H:%M:%S'):
        try:
            dt_obj = datetime.strptime(s[:19], parser)
            break
        except ValueError:
            continue
    if dt_obj is None:
        return s
    py_fmt = fmt.replace('%i', '%M').replace('%s', '%S')
    return dt_obj.strftime(py_fmt)


def _get_sqlite_demo_db() -> sqlite3.Connection:
    """Initializes or returns an in-memory SQLite database preloaded with ALL core, practice tables, views, and triggers."""
    global _SQLITE_DEMO_CONN
    if _SQLITE_DEMO_CONN is not None:
        return _SQLITE_DEMO_CONN

    conn = sqlite3.connect(':memory:', check_same_thread=False)
    conn.row_factory = sqlite3.Row

    # Register MySQL compatible functions in SQLite
    conn.create_function("now", 0, lambda: datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    conn.create_function("curdate", 0, lambda: datetime.now().strftime('%Y-%m-%d'))
    conn.create_function("curtime", 0, lambda: datetime.now().strftime('%H:%M:%S'))
    conn.create_function("concat", -1, lambda *args: "".join(str(a) if a is not None else "" for a in args))
    conn.create_function("ifnull", 2, lambda a, b: b if a is None else a)
    conn.create_function("greatest", -1, lambda *args: max([a for a in args if a is not None], default=None))
    conn.create_function("least", -1, lambda *args: min([a for a in args if a is not None], default=None))
    conn.create_function("date_format", 2, _mysql_date_format)
    conn.create_function("database", 0, lambda: "shopscope_practice_sandbox")
    conn.create_function("version", 0, lambda: "3.40 (Showcase Sandbox)")

    cursor = conn.cursor()

    # 1. Practice Tables (6)
    cursor.execute("""
        CREATE TABLE practice_departments (
            dept_id INTEGER PRIMARY KEY AUTOINCREMENT,
            dept_name TEXT NOT NULL,
            location TEXT,
            budget REAL NOT NULL DEFAULT 0.00
        );
    """)
    cursor.executemany("""
        INSERT INTO practice_departments (dept_id, dept_name, location, budget) VALUES (?, ?, ?, ?);
    """, PRACTICE_TABLES_SCHEMA['practice_departments']['sample_rows'])

    cursor.execute("""
        CREATE TABLE practice_employees (
            emp_id INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            hire_date TEXT NOT NULL,
            salary REAL NOT NULL,
            dept_id INTEGER,
            FOREIGN KEY (dept_id) REFERENCES practice_departments(dept_id)
        );
    """)
    cursor.executemany("""
        INSERT INTO practice_employees (emp_id, first_name, last_name, email, hire_date, salary, dept_id) VALUES (?, ?, ?, ?, ?, ?, ?);
    """, PRACTICE_TABLES_SCHEMA['practice_employees']['sample_rows'])

    cursor.execute("""
        CREATE TABLE practice_projects (
            project_id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_name TEXT NOT NULL,
            dept_id INTEGER NOT NULL,
            start_date TEXT NOT NULL,
            budget REAL NOT NULL,
            FOREIGN KEY (dept_id) REFERENCES practice_departments(dept_id)
        );
    """)
    cursor.executemany("""
        INSERT INTO practice_projects (project_id, project_name, dept_id, start_date, budget) VALUES (?, ?, ?, ?, ?);
    """, PRACTICE_TABLES_SCHEMA['practice_projects']['sample_rows'])

    cursor.execute("""
        CREATE TABLE practice_students (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            major TEXT NOT NULL,
            gpa REAL NOT NULL,
            enrollment_year INTEGER NOT NULL
        );
    """)
    cursor.executemany("""
        INSERT INTO practice_students (student_id, full_name, email, major, gpa, enrollment_year) VALUES (?, ?, ?, ?, ?, ?);
    """, PRACTICE_TABLES_SCHEMA['practice_students']['sample_rows'])

    cursor.execute("""
        CREATE TABLE practice_courses (
            course_id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_code TEXT UNIQUE NOT NULL,
            course_name TEXT NOT NULL,
            credits INTEGER NOT NULL DEFAULT 3,
            dept_name TEXT NOT NULL
        );
    """)
    cursor.executemany("""
        INSERT INTO practice_courses (course_id, course_code, course_name, credits, dept_name) VALUES (?, ?, ?, ?, ?);
    """, PRACTICE_TABLES_SCHEMA['practice_courses']['sample_rows'])

    cursor.execute("""
        CREATE TABLE practice_enrollments (
            enrollment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            semester TEXT NOT NULL,
            grade TEXT,
            FOREIGN KEY (student_id) REFERENCES practice_students(student_id),
            FOREIGN KEY (course_id) REFERENCES practice_courses(course_id)
        );
    """)
    cursor.executemany("""
        INSERT INTO practice_enrollments (enrollment_id, student_id, course_id, semester, grade) VALUES (?, ?, ?, ?, ?);
    """, PRACTICE_TABLES_SCHEMA['practice_enrollments']['sample_rows'])

    cursor.execute("""
        CREATE TABLE practice_audit_log (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            table_name TEXT NOT NULL,
            action_type TEXT NOT NULL,
            record_ref TEXT,
            details TEXT,
            logged_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.executemany("""
        INSERT INTO practice_audit_log (log_id, table_name, action_type, record_ref, details, logged_at) VALUES (?, ?, ?, ?, ?, ?);
    """, PRACTICE_TABLES_SCHEMA['practice_audit_log']['sample_rows'])

    # 2. Core ShopScope Tables (18)
    from services.catalog_fallback_service import CatalogFallbackService
    cats = CatalogFallbackService.get_categories()
    prods = CatalogFallbackService.get_products()

    # categories
    cursor.execute("""
        CREATE TABLE categories (
            category_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            slug TEXT UNIQUE NOT NULL,
            description TEXT
        );
    """)
    for c in cats:
        cursor.execute("INSERT INTO categories (category_id, name, slug, description) VALUES (?, ?, ?, ?);",
                       (c['category_id'], c['name'], c['slug'], c.get('description', '')))

    # subcategories
    cursor.execute("""
        CREATE TABLE subcategories (
            subcategory_id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            slug TEXT NOT NULL,
            description TEXT,
            FOREIGN KEY (category_id) REFERENCES categories(category_id)
        );
    """)
    subcat_rows = [
        (1, 1, 'Smartphones & Mobiles', 'smartphones', 'Flagship and mid-range mobile smartphones'),
        (2, 2, 'Laptops & Ultrabooks', 'laptops', 'Productivity, ultrabooks, and gaming laptops'),
        (3, 3, 'Audio & Headphones', 'audio_headphones', 'Over-ear headphones, wireless earbuds, and audio gear'),
        (4, 4, 'Storage Devices & SSDs', 'storage_devices', 'External hard drives, portable SSDs, and flash memory'),
        (5, 5, 'Monitors & Displays', 'monitors_displays', 'Gaming, ultrawide, and productivity monitors'),
        (6, 1, "Flagship Phones", 'flagship_phones', 'Premium flagship mobile smartphones'),
        (7, 2, "Gaming Laptops", 'gaming_laptops', 'High-performance gaming laptops')
    ]
    cursor.executemany("INSERT INTO subcategories (subcategory_id, category_id, name, slug, description) VALUES (?, ?, ?, ?, ?);", subcat_rows)

    # retailers
    cursor.execute("""
        CREATE TABLE retailers (
            retailer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            retailer_code TEXT UNIQUE NOT NULL,
            base_url TEXT NOT NULL,
            connection_status TEXT DEFAULT 'connected'
        );
    """)
    retailer_rows = [
        (1, 'Amazon India', 'amazon_in', 'https://www.amazon.in', 'connected'),
        (2, 'Flipkart', 'flipkart', 'https://www.flipkart.com', 'connected'),
        (3, 'Croma', 'croma', 'https://www.croma.com', 'connected'),
        (4, 'Reliance Digital', 'reliance_digital', 'https://www.reliancedigital.in', 'connected')
    ]
    cursor.executemany("INSERT INTO retailers (retailer_id, name, retailer_code, base_url, connection_status) VALUES (?, ?, ?, ?, ?);", retailer_rows)

    # products
    cursor.execute("""
        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            brand TEXT,
            category_id INTEGER,
            subcategory_id INTEGER,
            current_price REAL NOT NULL,
            mrp_inr REAL,
            stock_quantity INTEGER DEFAULT 50,
            rating_rate REAL DEFAULT 4.5,
            rating_count INTEGER DEFAULT 100,
            is_demo INTEGER DEFAULT 0,
            FOREIGN KEY (category_id) REFERENCES categories(category_id)
        );
    """)
    for p in prods:
        cursor.execute("""
            INSERT INTO products (product_id, title, brand, category_id, subcategory_id, current_price, mrp_inr, stock_quantity, rating_rate, rating_count, is_demo)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (p['product_id'], p['title'], p.get('brand', 'General'), p.get('category_id', 1), p.get('subcategory_id', 1),
              float(p.get('current_price', 0)), float(p.get('mrp_inr', 0)),
              int(p.get('stock_quantity', 45)), float(p.get('rating_rate', 4.5)),
              int(p.get('rating_count', 120)), 0))

    # retailer_products
    cursor.execute("""
        CREATE TABLE retailer_products (
            retailer_product_id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            retailer_id INTEGER NOT NULL,
            retailer_sku TEXT,
            product_url TEXT,
            selling_price REAL NOT NULL,
            mrp REAL,
            stock_status TEXT DEFAULT 'in_stock',
            FOREIGN KEY (product_id) REFERENCES products(product_id),
            FOREIGN KEY (retailer_id) REFERENCES retailers(retailer_id)
        );
    """)
    rp_rows = [
        (1, 9, 1, 'B0CM5SRXP8', 'https://www.amazon.in/dp/B0CM5SRXP8', 189990.00, 199990.00, 'in_stock'),
        (2, 9, 2, 'itm129a0f023058a', 'https://www.flipkart.com/search?q=Apple+MacBook+Pro+14+M3+Pro', 194900.00, 199990.00, 'in_stock'),
        (3, 9, 4, '493912440', 'https://www.reliancedigital.in/search?q=Apple+MacBook+Pro+14', 189990.00, 199990.00, 'in_stock'),
        (4, 18, 1, 'B0B7CQ2CHH', 'https://www.amazon.in/dp/B0B7CQ2CHH', 9499.00, 14500.00, 'in_stock'),
        (5, 18, 4, '493178990', 'https://www.reliancedigital.in/search?q=WD+Black+SN850X+1TB', 9499.00, 14500.00, 'in_stock'),
        (6, 1, 1, 'B0CHX1W1XY', 'https://www.amazon.in/dp/B0CHX1W1XY', 69900.00, 79900.00, 'in_stock')
    ]
    cursor.executemany("INSERT INTO retailer_products (retailer_product_id, product_id, retailer_id, retailer_sku, product_url, selling_price, mrp, stock_status) VALUES (?, ?, ?, ?, ?, ?, ?, ?);", rp_rows)

    # customers
    cursor.execute("""
        CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            role TEXT DEFAULT 'customer',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.execute("INSERT INTO customers (customer_id, email, first_name, last_name, role) VALUES (1, 'admin@shopscope.com', 'System', 'Admin', 'admin');")
    cursor.execute("INSERT INTO customers (customer_id, email, first_name, last_name, role) VALUES (2, 'student@univ.edu', 'Rahul', 'Sharma', 'customer');")
    cursor.execute("INSERT INTO customers (customer_id, email, first_name, last_name, role) VALUES (3, 'faculty@univ.edu', 'Dr. Arun', 'Kumar', 'admin');")

    # orders
    cursor.execute("""
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            order_date TEXT DEFAULT CURRENT_TIMESTAMP,
            total_amount REAL NOT NULL,
            status TEXT DEFAULT 'DELIVERED',
            shipping_address TEXT DEFAULT 'Campus Hostel Block A, Bengaluru',
            payment_method TEXT DEFAULT 'Razorpay (UPI)',
            payment_status TEXT DEFAULT 'PAID',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );
    """)
    cursor.execute("INSERT INTO orders (order_id, customer_id, order_date, total_amount, status, created_at) VALUES (1, 2, '2026-10-15 10:30:00', 189990.00, 'DELIVERED', '2026-10-15 10:30:00');")
    cursor.execute("INSERT INTO orders (order_id, customer_id, order_date, total_amount, status, created_at) VALUES (2, 2, '2026-11-12 14:20:00', 9499.00, 'DELIVERED', '2026-11-12 14:20:00');")
    cursor.execute("INSERT INTO orders (order_id, customer_id, order_date, total_amount, status, created_at) VALUES (3, 3, '2026-11-24 18:05:00', 139800.00, 'SHIPPED', '2026-11-24 18:05:00');")

    # order_items
    cursor.execute("""
        CREATE TABLE order_items (
            order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            subtotal REAL NOT NULL,
            price_at_purchase REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
    """)
    cursor.execute("INSERT INTO order_items (order_item_id, order_id, product_id, quantity, unit_price, subtotal, price_at_purchase) VALUES (1, 1, 9, 1, 189990.00, 189990.00, 189990.00);")
    cursor.execute("INSERT INTO order_items (order_item_id, order_id, product_id, quantity, unit_price, subtotal, price_at_purchase) VALUES (2, 2, 18, 1, 9499.00, 9499.00, 9499.00);")
    cursor.execute("INSERT INTO order_items (order_item_id, order_id, product_id, quantity, unit_price, subtotal, price_at_purchase) VALUES (3, 3, 1, 2, 69900.00, 139800.00, 69900.00);")

    # cart_items
    cursor.execute("""
        CREATE TABLE cart_items (
            cart_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER DEFAULT 1,
            added_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
    """)
    cursor.execute("INSERT INTO cart_items (cart_item_id, customer_id, product_id, quantity) VALUES (1, 2, 1, 1);")

    # reviews
    cursor.execute("""
        CREATE TABLE reviews (
            review_id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            customer_id INTEGER NOT NULL,
            rating INTEGER NOT NULL,
            review_text TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(product_id),
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );
    """)
    cursor.execute("INSERT INTO reviews (review_id, product_id, customer_id, rating, review_text) VALUES (1, 9, 2, 5, 'Exceptional performance with M3 Pro chip. Seamless multitasking.');")
    cursor.execute("INSERT INTO reviews (review_id, product_id, customer_id, rating, review_text) VALUES (2, 18, 2, 5, 'Super fast load times on PS5 and PC gaming.');")

    # price_history
    cursor.execute("""
        CREATE TABLE price_history (
            history_id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            old_price REAL NOT NULL,
            new_price REAL NOT NULL,
            price_change REAL NOT NULL,
            change_reason TEXT DEFAULT 'Market Adjustment',
            changed_at TEXT DEFAULT CURRENT_TIMESTAMP,
            price REAL NOT NULL,
            recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
    """)
    cursor.execute("INSERT INTO price_history (history_id, product_id, old_price, new_price, price_change, change_reason, price) VALUES (1, 9, 204990.00, 199990.00, -5000.00, 'Festival Offer', 199990.00);")
    cursor.execute("INSERT INTO price_history (history_id, product_id, old_price, new_price, price_change, change_reason, price) VALUES (2, 9, 199990.00, 189990.00, -10000.00, 'Retailer Price Match', 189990.00);")
    cursor.execute("INSERT INTO price_history (history_id, product_id, old_price, new_price, price_change, change_reason, price) VALUES (3, 18, 11499.00, 10499.00, -1000.00, 'Seasonal Drop', 10499.00);")
    cursor.execute("INSERT INTO price_history (history_id, product_id, old_price, new_price, price_change, change_reason, price) VALUES (4, 18, 10499.00, 9499.00, -1000.00, 'Flash Sale', 9499.00);")
    cursor.execute("INSERT INTO price_history (history_id, product_id, old_price, new_price, price_change, change_reason, price) VALUES (5, 1, 79900.00, 74900.00, -5000.00, 'Bank Discount', 74900.00);")
    cursor.execute("INSERT INTO price_history (history_id, product_id, old_price, new_price, price_change, change_reason, price) VALUES (6, 1, 74900.00, 69900.00, -5000.00, 'Price Match', 69900.00);")

    # retailer_price_history
    cursor.execute("""
        CREATE TABLE retailer_price_history (
            history_id INTEGER PRIMARY KEY AUTOINCREMENT,
            retailer_product_id INTEGER NOT NULL,
            price REAL NOT NULL,
            recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (retailer_product_id) REFERENCES retailer_products(retailer_product_id)
        );
    """)
    cursor.execute("INSERT INTO retailer_price_history (history_id, retailer_product_id, price) VALUES (1, 1, 189990.00);")
    cursor.execute("INSERT INTO retailer_price_history (history_id, retailer_product_id, price) VALUES (2, 4, 9499.00);")

    # price_alerts
    cursor.execute("""
        CREATE TABLE price_alerts (
            alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            target_price REAL NOT NULL,
            is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
    """)
    cursor.execute("INSERT INTO price_alerts (alert_id, customer_id, product_id, target_price, is_active) VALUES (1, 2, 9, 180000.00, 1);")

    # notifications
    cursor.execute("""
        CREATE TABLE notifications (
            notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );
    """)
    cursor.execute("INSERT INTO notifications (notification_id, customer_id, title, message, is_read) VALUES (1, 2, 'Welcome to ShopScope', 'Explore cross-retailer comparison and live DBMS analytics.', 0);")

    # analysis_history
    cursor.execute("""
        CREATE TABLE analysis_history (
            analysis_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER,
            dataset_name TEXT,
            row_count INTEGER,
            col_count INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.execute("INSERT INTO analysis_history (analysis_id, customer_id, dataset_name, row_count, col_count) VALUES (1, 1, 'Retail_Sales_Q3_Sample.csv', 120, 8);")

    # analytics_snapshots
    cursor.execute("""
        CREATE TABLE analytics_snapshots (
            snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
            metric_name TEXT NOT NULL,
            metric_value REAL NOT NULL,
            captured_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.execute("INSERT INTO analytics_snapshots (snapshot_id, metric_name, metric_value) VALUES (1, 'total_revenue', 199489.00);")
    cursor.execute("INSERT INTO analytics_snapshots (snapshot_id, metric_name, metric_value) VALUES (2, 'avg_order_value', 99744.50);")

    # auth_otps
    cursor.execute("""
        CREATE TABLE auth_otps (
            otp_id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            otp_hash TEXT NOT NULL,
            purpose TEXT NOT NULL,
            expires_at TEXT NOT NULL
        );
    """)

    # currency_cache
    cursor.execute("""
        CREATE TABLE currency_cache (
            cache_id INTEGER PRIMARY KEY AUTOINCREMENT,
            currency_code TEXT UNIQUE NOT NULL,
            rate_to_inr REAL NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.execute("INSERT INTO currency_cache (cache_id, currency_code, rate_to_inr) VALUES (1, 'USD', 92.35);")

    # 3. Pre-seeded Analytical & Practice Views (matches database/triggers_and_views.sql)
    cursor.execute("""
        CREATE VIEW IF NOT EXISTS vw_category_sales AS
        SELECT
            c.category_id,
            c.name AS category_name,
            COUNT(DISTINCT p.product_id) AS total_products,
            COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.quantity ELSE 0 END), 0) AS total_units_sold,
            COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.quantity ELSE 0 END), 0) AS units_sold,
            COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.subtotal ELSE 0.00 END), 0.00) AS total_revenue
        FROM categories c
        LEFT JOIN products p ON c.category_id = p.category_id
        LEFT JOIN order_items oi ON p.product_id = oi.product_id
        LEFT JOIN orders o ON oi.order_id = o.order_id AND UPPER(o.status) != 'CANCELLED'
        GROUP BY c.category_id, c.name;
    """)

    cursor.execute("""
        CREATE VIEW IF NOT EXISTS vw_product_analytics AS
        SELECT
            p.product_id,
            p.title,
            c.name AS category_name,
            p.current_price,
            p.stock_quantity,
            p.rating_rate,
            p.rating_count,
            COALESCE(MIN(ph.new_price), p.current_price) AS min_historical_price,
            COALESCE(MAX(ph.new_price), p.current_price) AS max_historical_price,
            COUNT(DISTINCT ph.history_id) AS total_price_changes,
            COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.quantity ELSE 0 END), 0) AS units_sold,
            COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.subtotal ELSE 0.00 END), 0.00) AS total_sales_revenue
        FROM products p
        JOIN categories c ON p.category_id = c.category_id
        LEFT JOIN price_history ph ON p.product_id = ph.product_id
        LEFT JOIN order_items oi ON p.product_id = oi.product_id
        LEFT JOIN orders o ON oi.order_id = o.order_id AND UPPER(o.status) != 'CANCELLED'
        GROUP BY p.product_id, p.title, c.name, p.current_price, p.stock_quantity, p.rating_rate, p.rating_count;
    """)

    cursor.execute("""
        CREATE VIEW IF NOT EXISTS vw_monthly_order_trends AS
        SELECT
            date_format(order_date, '%Y-%m') AS order_month,
            COUNT(order_id) AS total_orders,
            ROUND(COALESCE(SUM(total_amount), 0.00), 2) AS total_revenue,
            ROUND(COALESCE(AVG(total_amount), 0.00), 2) AS average_order_value
        FROM orders
        WHERE UPPER(status) != 'CANCELLED'
        GROUP BY date_format(order_date, '%Y-%m')
        ORDER BY order_month ASC;
    """)

    cursor.execute("""
        CREATE VIEW IF NOT EXISTS vw_top_volatile_products AS
        SELECT
            p.product_id,
            p.title,
            c.name AS category_name,
            p.current_price,
            MIN(ph.new_price) AS lowest_price,
            MAX(ph.new_price) AS highest_price,
            ROUND(MAX(ph.new_price) - MIN(ph.new_price), 2) AS price_spread,
            COUNT(ph.history_id) AS price_adjustments_count
        FROM products p
        JOIN categories c ON p.category_id = c.category_id
        JOIN price_history ph ON p.product_id = ph.product_id
        GROUP BY p.product_id, p.title, c.name, p.current_price
        HAVING COUNT(ph.history_id) > 1
        ORDER BY price_spread DESC;
    """)

    cursor.execute("""
        CREATE VIEW IF NOT EXISTS vw_dept_salary_summary AS
        SELECT
            d.dept_id,
            d.dept_name,
            d.location,
            d.budget AS dept_budget,
            COUNT(e.emp_id) AS total_staff,
            ROUND(COALESCE(AVG(e.salary), 0), 2) AS avg_salary,
            ROUND(COALESCE(MAX(e.salary), 0), 2) AS max_salary
        FROM practice_departments d
        LEFT JOIN practice_employees e ON d.dept_id = e.dept_id
        GROUP BY d.dept_id, d.dept_name, d.location, d.budget;
    """)

    cursor.execute("""
        CREATE VIEW IF NOT EXISTS vw_product_catalog_analytics AS
        SELECT
            p.product_id,
            p.title,
            p.brand,
            c.name AS category_name,
            p.current_price,
            p.mrp_inr,
            p.stock_quantity,
            p.rating_rate,
            p.rating_count
        FROM products p
        JOIN categories c ON p.category_id = c.category_id;
    """)

    # 4. Pre-seeded Practice & Application Triggers
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_practice_emp_salary_audit
        AFTER UPDATE ON practice_employees
        FOR EACH ROW
        WHEN (OLD.salary != NEW.salary)
        BEGIN
            INSERT INTO practice_audit_log (table_name, action_type, record_ref, details, logged_at)
            VALUES (
                'practice_employees',
                'SALARY_UPDATE',
                'emp_id=' || NEW.emp_id,
                NEW.first_name || ' ' || NEW.last_name || ': ' || OLD.salary || ' -> ' || NEW.salary,
                now()
            );
        END;
    """)

    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_after_product_price_update
        AFTER UPDATE ON products
        FOR EACH ROW
        WHEN (OLD.current_price != NEW.current_price)
        BEGIN
            INSERT INTO price_history (product_id, old_price, new_price, price_change, change_reason, changed_at, price)
            VALUES (NEW.product_id, OLD.current_price, NEW.current_price, ROUND(NEW.current_price - OLD.current_price, 2), 'Trigger Audit Log', now(), NEW.current_price);
        END;
    """)

    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_after_order_item_insert
        AFTER INSERT ON order_items
        FOR EACH ROW
        BEGIN
            UPDATE products
            SET stock_quantity = MAX(0, stock_quantity - NEW.quantity)
            WHERE product_id = NEW.product_id;
        END;
    """)

    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_after_review_insert
        AFTER INSERT ON reviews
        FOR EACH ROW
        BEGIN
            UPDATE products
            SET rating_rate = (SELECT ROUND(AVG(rating), 2) FROM reviews WHERE product_id = NEW.product_id),
                rating_count = (SELECT COUNT(*) FROM reviews WHERE product_id = NEW.product_id)
            WHERE product_id = NEW.product_id;
        END;
    """)

    conn.commit()
    _SQLITE_DEMO_CONN = conn
    return _SQLITE_DEMO_CONN


class PracticeDbService:
    """Database Lab Service: Schema Discovery, Query Execution, and Safe Data Management."""

    @classmethod
    def ensure_practice_tables_mysql(cls) -> bool:
        """Creates and populates practice tables in active MySQL database if reachable."""
        try:
            with get_db_cursor(commit=True) as cursor:
                # 1. practice_departments
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS practice_departments (
                        dept_id INT AUTO_INCREMENT PRIMARY KEY,
                        dept_name VARCHAR(100) NOT NULL,
                        location VARCHAR(100) NULL,
                        budget DECIMAL(12,2) NOT NULL DEFAULT 0.00
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

                # 2. practice_employees
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS practice_employees (
                        emp_id INT AUTO_INCREMENT PRIMARY KEY,
                        first_name VARCHAR(50) NOT NULL,
                        last_name VARCHAR(50) NOT NULL,
                        email VARCHAR(100) NOT NULL UNIQUE,
                        hire_date DATE NOT NULL,
                        salary DECIMAL(10,2) NOT NULL,
                        dept_id INT NULL,
                        FOREIGN KEY (dept_id) REFERENCES practice_departments(dept_id) ON DELETE SET NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

                # 3. practice_projects
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS practice_projects (
                        project_id INT AUTO_INCREMENT PRIMARY KEY,
                        project_name VARCHAR(150) NOT NULL,
                        dept_id INT NOT NULL,
                        start_date DATE NOT NULL,
                        budget DECIMAL(12,2) NOT NULL,
                        FOREIGN KEY (dept_id) REFERENCES practice_departments(dept_id) ON DELETE CASCADE
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

                # 4. practice_students
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS practice_students (
                        student_id INT AUTO_INCREMENT PRIMARY KEY,
                        full_name VARCHAR(100) NOT NULL,
                        email VARCHAR(100) NOT NULL UNIQUE,
                        major VARCHAR(100) NOT NULL,
                        gpa DECIMAL(3,2) NOT NULL,
                        enrollment_year INT NOT NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

                # 5. practice_courses
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS practice_courses (
                        course_id INT AUTO_INCREMENT PRIMARY KEY,
                        course_code VARCHAR(20) NOT NULL UNIQUE,
                        course_name VARCHAR(100) NOT NULL,
                        credits INT NOT NULL DEFAULT 3,
                        dept_name VARCHAR(100) NOT NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

                # 6. practice_enrollments
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS practice_enrollments (
                        enrollment_id INT AUTO_INCREMENT PRIMARY KEY,
                        student_id INT NOT NULL,
                        course_id INT NOT NULL,
                        semester VARCHAR(20) NOT NULL,
                        grade VARCHAR(5) NULL,
                        FOREIGN KEY (student_id) REFERENCES practice_students(student_id) ON DELETE CASCADE,
                        FOREIGN KEY (course_id) REFERENCES practice_courses(course_id) ON DELETE CASCADE
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

                # 7. practice_audit_log
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS practice_audit_log (
                        log_id INT AUTO_INCREMENT PRIMARY KEY,
                        table_name VARCHAR(64) NOT NULL,
                        action_type VARCHAR(30) NOT NULL,
                        record_ref VARCHAR(100) NULL,
                        details VARCHAR(255) NULL,
                        logged_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

                # Populate default data if empty
                cursor.execute("SELECT COUNT(*) AS cnt FROM practice_departments;")
                if cursor.fetchone()['cnt'] == 0:
                    cursor.executemany("""
                        INSERT INTO practice_departments (dept_id, dept_name, location, budget) VALUES (%s, %s, %s, %s);
                    """, PRACTICE_TABLES_SCHEMA['practice_departments']['sample_rows'])

                cursor.execute("SELECT COUNT(*) AS cnt FROM practice_employees;")
                if cursor.fetchone()['cnt'] == 0:
                    cursor.executemany("""
                        INSERT INTO practice_employees (emp_id, first_name, last_name, email, hire_date, salary, dept_id) VALUES (%s, %s, %s, %s, %s, %s, %s);
                    """, PRACTICE_TABLES_SCHEMA['practice_employees']['sample_rows'])

                cursor.execute("SELECT COUNT(*) AS cnt FROM practice_projects;")
                if cursor.fetchone()['cnt'] == 0:
                    cursor.executemany("""
                        INSERT INTO practice_projects (project_id, project_name, dept_id, start_date, budget) VALUES (%s, %s, %s, %s, %s);
                    """, PRACTICE_TABLES_SCHEMA['practice_projects']['sample_rows'])

                cursor.execute("SELECT COUNT(*) AS cnt FROM practice_students;")
                if cursor.fetchone()['cnt'] == 0:
                    cursor.executemany("""
                        INSERT INTO practice_students (student_id, full_name, email, major, gpa, enrollment_year) VALUES (%s, %s, %s, %s, %s, %s);
                    """, PRACTICE_TABLES_SCHEMA['practice_students']['sample_rows'])

                cursor.execute("SELECT COUNT(*) AS cnt FROM practice_courses;")
                if cursor.fetchone()['cnt'] == 0:
                    cursor.executemany("""
                        INSERT INTO practice_courses (course_id, course_code, course_name, credits, dept_name) VALUES (%s, %s, %s, %s, %s);
                    """, PRACTICE_TABLES_SCHEMA['practice_courses']['sample_rows'])

                cursor.execute("SELECT COUNT(*) AS cnt FROM practice_enrollments;")
                if cursor.fetchone()['cnt'] == 0:
                    cursor.executemany("""
                        INSERT INTO practice_enrollments (enrollment_id, student_id, course_id, semester, grade) VALUES (%s, %s, %s, %s, %s);
                    """, PRACTICE_TABLES_SCHEMA['practice_enrollments']['sample_rows'])

                return True
        except Exception:
            return False

    @classmethod
    def get_database_status(cls) -> Dict[str, Any]:
        """Returns database connection status and engine metadata without exposing credentials."""
        try:
            with get_db_cursor(commit=False, dictionary=True) as cursor:
                cursor.execute("SELECT DATABASE() AS current_db, VERSION() AS mysql_ver;")
                row = cursor.fetchone()
                return {
                    'is_connected': True,
                    'engine': 'MySQL Relational Engine',
                    'database_name': row['current_db'] or 'shopscope_db',
                    'version': row['mysql_ver'] or '8.0',
                    'mode': 'Live Cloud / Local MySQL'
                }
        except Exception:
            return {
                'is_connected': False,
                'engine': 'SQLite In-Memory Academic Showcase',
                'database_name': 'shopscope_practice_sandbox',
                'version': '3.40 (Isolated Showcase Sandbox)',
                'mode': 'Interactive Showcase Sandbox (Zero-Downtime Demo)'
            }

    @staticmethod
    def _serialize_row(r: Dict[str, Any]) -> Dict[str, Any]:
        """Normalizes MySQL/SQLite row values into JSON-safe Python primitives."""
        clean_row = {}
        for k, v in r.items():
            if isinstance(v, (datetime, dt_date, dt_time)):
                clean_row[k] = str(v)
            elif isinstance(v, Decimal):
                clean_row[k] = float(v)
            elif isinstance(v, bytes):
                clean_row[k] = v.decode('utf-8', errors='replace')
            else:
                clean_row[k] = v
        return clean_row

    @classmethod
    def _build_table_entry(cls, t_name: str, cnt: int, is_view: bool, user_tables: set) -> Dict[str, Any]:
        """Categorizes a table or view into Custom, Practice, Database Views, or Core."""
        clean_name = t_name.strip().lower()
        if is_view:
            return {
                'table_name': t_name,
                'row_count': cnt,
                'is_practice': True,
                'is_custom': False,
                'is_view': True,
                'category': 'Database Views'
            }

        is_practice = clean_name.startswith('practice_')
        is_custom = clean_name in user_tables or (not is_practice and clean_name not in PROTECTED_CORE_TABLES)

        if is_custom:
            category = 'Custom Created Tables'
            is_practice = True
        elif is_practice:
            category = 'Practice Sandbox'
        else:
            category = 'Core ShopScope'

        return {
            'table_name': t_name,
            'row_count': cnt,
            'is_practice': is_practice,
            'is_custom': is_custom,
            'is_view': False,
            'category': category
        }

    @classmethod
    def list_all_tables(cls) -> List[Dict[str, Any]]:
        """Returns all tables and views with row count and category metadata."""
        tables = []
        user_tables = SqlSafetyService.get_user_created_tables()

        try:
            with get_db_cursor(commit=False, dictionary=True) as cursor:
                cursor.execute("SHOW FULL TABLES;")
                rows = cursor.fetchall()
                for r in rows:
                    vals = list(r.values())
                    t_name = vals[0]
                    t_type = str(vals[1]).upper() if len(vals) > 1 else 'BASE TABLE'
                    is_view = (t_type == 'VIEW')
                    try:
                        cursor.execute(f"SELECT COUNT(*) AS cnt FROM `{t_name}`;")
                        cnt = cursor.fetchone()['cnt']
                    except Exception:
                        cnt = 0
                    tables.append(cls._build_table_entry(t_name, cnt, is_view, user_tables))
        except Exception:
            # SQLite fallback
            conn = _get_sqlite_demo_db()
            cursor = conn.cursor()
            cursor.execute("SELECT name, type FROM sqlite_master WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%';")
            rows = cursor.fetchall()
            for r in rows:
                t_name = r['name']
                is_view = (r['type'] == 'view')
                try:
                    cursor.execute(f"SELECT COUNT(*) AS cnt FROM `{t_name}`;")
                    cnt = cursor.fetchone()['cnt']
                except Exception:
                    cnt = 0
                tables.append(cls._build_table_entry(t_name, cnt, is_view, user_tables))

        cat_order = {'Custom Created Tables': 0, 'Practice Sandbox': 1, 'Database Views': 2, 'Core ShopScope': 3}
        tables.sort(key=lambda t: (cat_order.get(t['category'], 4), t['table_name']))
        return tables

    @classmethod
    def get_table_schema(cls, table_name: str) -> Dict[str, Any]:
        """Returns schema metadata for a specified table or view: columns, types, nullability, keys."""
        safe_name = re.sub(r'[^a-zA-Z0-9_]', '', table_name)
        columns = []
        total_rows = 0
        is_view = False

        # Check practice schema metadata first
        if safe_name in PRACTICE_TABLES_SCHEMA:
            meta = PRACTICE_TABLES_SCHEMA[safe_name]
            columns = list(meta['columns'])

        try:
            with get_db_cursor(commit=False, dictionary=True) as cursor:
                cursor.execute("SHOW FULL TABLES LIKE %s;", (safe_name,))
                tbl_info = cursor.fetchone()
                if tbl_info and len(tbl_info) > 1 and str(list(tbl_info.values())[1]).upper() == 'VIEW':
                    is_view = True
                cursor.execute(f"DESCRIBE `{safe_name}`;")
                desc_rows = cursor.fetchall()
                if desc_rows:
                    columns = [{
                        'name': r['Field'],
                        'type': r['Type'],
                        'null': r['Null'],
                        'key': r['Key'],
                        'extra': r.get('Extra', '')
                    } for r in desc_rows]
                cursor.execute(f"SELECT COUNT(*) AS cnt FROM `{safe_name}`;")
                total_rows = cursor.fetchone()['cnt']
        except Exception:
            conn = _get_sqlite_demo_db()
            cursor = conn.cursor()
            try:
                cursor.execute("SELECT type FROM sqlite_master WHERE name = ?;", (safe_name,))
                row_meta = cursor.fetchone()
                if row_meta and row_meta['type'] == 'view':
                    is_view = True
                cursor.execute(f"PRAGMA table_info(`{safe_name}`);")
                p_rows = cursor.fetchall()
                if p_rows:
                    columns = [{
                        'name': r['name'],
                        'type': r['type'] or 'TEXT',
                        'null': 'NO' if r['notnull'] else 'YES',
                        'key': 'PRI' if r['pk'] else '',
                        'extra': 'PRIMARY KEY' if r['pk'] else ''
                    } for r in p_rows]
                cursor.execute(f"SELECT COUNT(*) AS cnt FROM `{safe_name}`;")
                total_rows = cursor.fetchone()['cnt']
            except Exception:
                pass

        user_tables = SqlSafetyService.get_user_created_tables()
        is_custom = (not is_view) and (safe_name in user_tables or (not safe_name.startswith('practice_') and safe_name not in PROTECTED_CORE_TABLES))

        return {
            'table_name': safe_name,
            'is_practice': safe_name.startswith('practice_') or is_custom or is_view,
            'is_custom': is_custom,
            'is_view': is_view,
            'total_rows': total_rows,
            'columns': columns
        }

    @classmethod
    def get_table_records(cls, table_name: str, limit: int = 50, offset: int = 0) -> Dict[str, Any]:
        """Fetches paginated records from a table or view."""
        safe_name = re.sub(r'[^a-zA-Z0-9_]', '', table_name)
        columns = []
        rows = []
        total = 0

        try:
            with get_db_cursor(commit=False, dictionary=True) as cursor:
                cursor.execute(f"SELECT COUNT(*) AS cnt FROM `{safe_name}`;")
                total = cursor.fetchone()['cnt']
                cursor.execute(f"SELECT * FROM `{safe_name}` LIMIT %s OFFSET %s;", (limit, offset))
                records = cursor.fetchall()
                if records:
                    columns = list(records[0].keys())
                    rows = [cls._serialize_row(r) for r in records]
                else:
                    schema_info = cls.get_table_schema(safe_name)
                    columns = [c['name'] for c in schema_info['columns']]
        except Exception:
            conn = _get_sqlite_demo_db()
            cursor = conn.cursor()
            try:
                cursor.execute(f"SELECT COUNT(*) AS cnt FROM `{safe_name}`;")
                total = cursor.fetchone()['cnt']
                cursor.execute(f"SELECT * FROM `{safe_name}` LIMIT ? OFFSET ?;", (limit, offset))
                sqlite_records = cursor.fetchall()
                if sqlite_records:
                    columns = list(sqlite_records[0].keys())
                    rows = [dict(r) for r in sqlite_records]
                else:
                    schema_info = cls.get_table_schema(safe_name)
                    columns = [c['name'] for c in schema_info['columns']]
            except Exception:
                pass

        return {
            'table_name': safe_name,
            'columns': columns,
            'rows': rows,
            'total_count': total,
            'limit': limit,
            'offset': offset
        }

    @classmethod
    def execute_sql_query(cls, sql_query: str, execution_mode: str = 'auto', customer_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Executes single or multi-statement SQL queries (including Views, Triggers, SHOW, DESCRIBE)
        with strict safety validation, performance timing, and dual MySQL/SQLite compatibility.
        """
        # 1. Safety validation
        is_valid, err_msg = SqlSafetyService.validate_query(sql_query, execution_mode)
        if not is_valid:
            cls.log_query_execution(sql_query, execution_mode, customer_id, 0.0, 0, False, err_msg)
            return {
                'status': 'error',
                'message': err_msg,
                'columns': [],
                'rows': [],
                'row_count': 0,
                'affected_rows': 0,
                'duration_ms': 0.0
            }

        start_time = time.perf_counter()
        statements = SqlSafetyService.split_statements(SqlSafetyService.strip_sql_comments(sql_query))

        columns: List[str] = []
        rows: List[Dict[str, Any]] = []
        affected = 0
        error_note = None
        executed_statements = 0
        last_stmt_type = 'SELECT'
        last_ddl_info = ('', '')
        result_verbs = {'SELECT', 'SHOW', 'DESCRIBE', 'DESC', 'EXPLAIN', 'PRAGMA'}

        # Check if MySQL is available
        mysql_available = False
        try:
            with get_db_cursor(commit=(execution_mode != 'read_only'), dictionary=True) as cursor:
                mysql_available = True
                for stmt in statements:
                    stmt_type = SqlSafetyService.get_statement_type(stmt)
                    last_stmt_type = stmt_type
                    safe_stmt = SqlSafetyService.apply_safety_limit(stmt) if stmt_type == 'SELECT' else stmt

                    cursor.execute(safe_stmt)
                    executed_statements += 1

                    if stmt_type in result_verbs:
                        results = cursor.fetchall()
                        if results:
                            columns = list(results[0].keys())
                            rows = [cls._serialize_row(r) for r in results]
                        else:
                            columns = []
                            rows = []
                    else:
                        affected += cursor.rowcount if hasattr(cursor, 'rowcount') and cursor.rowcount > 0 else 1

                    if stmt_type in {'CREATE', 'DROP'}:
                        obj_type, obj_name = SqlSafetyService.get_ddl_target(stmt)
                        last_ddl_info = (obj_type, obj_name)
                        if stmt_type == 'CREATE' and obj_type == 'TABLE' and obj_name:
                            SqlSafetyService.register_user_table(obj_name)
                        elif stmt_type == 'DROP' and obj_type == 'TABLE' and obj_name:
                            SqlSafetyService.unregister_user_table(obj_name)
        except Exception as my_err:
            if mysql_available:
                error_note = str(my_err)
            else:
                # MySQL was offline; run in SQLite sandbox
                pass

        # If MySQL was not available or offline, run in SQLite showcase sandbox
        if not mysql_available and not error_note:
            try:
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                for stmt in statements:
                    stmt_type = SqlSafetyService.get_statement_type(stmt)
                    last_stmt_type = stmt_type
                    safe_stmt = SqlSafetyService.apply_safety_limit(stmt) if stmt_type == 'SELECT' else stmt
                    sqlite_stmts, effective_type = _prepare_sqlite_statements(safe_stmt)

                    for sq_stmt in sqlite_stmts:
                        cursor.execute(sq_stmt)

                    executed_statements += 1

                    if stmt_type in result_verbs or effective_type in result_verbs:
                        sqlite_results = cursor.fetchall()
                        if sqlite_results:
                            columns = list(sqlite_results[0].keys())
                            rows = [dict(r) for r in sqlite_results]
                        else:
                            columns = []
                            rows = []
                    else:
                        affected += cursor.rowcount if cursor.rowcount > 0 else 1

                    if stmt_type in {'CREATE', 'DROP'}:
                        obj_type, obj_name = SqlSafetyService.get_ddl_target(stmt)
                        last_ddl_info = (obj_type, obj_name)
                        if stmt_type == 'CREATE' and obj_type == 'TABLE' and obj_name:
                            SqlSafetyService.register_user_table(obj_name)
                        elif stmt_type == 'DROP' and obj_type == 'TABLE' and obj_name:
                            SqlSafetyService.unregister_user_table(obj_name)

                conn.commit()
            except Exception as sql_err:
                error_note = str(sql_err)

        end_time = time.perf_counter()
        duration_ms = round((end_time - start_time) * 1000, 2)

        if error_note:
            cls.log_query_execution(sql_query, execution_mode, customer_id, duration_ms, 0, False, error_note)
            return {
                'status': 'error',
                'message': f"Query Execution Error: {error_note}",
                'columns': [],
                'rows': [],
                'row_count': 0,
                'affected_rows': 0,
                'duration_ms': duration_ms
            }

        obj_type, obj_name = last_ddl_info
        if len(statements) > 1:
            summary_msg = f"Executed {executed_statements} batch statement(s) successfully in {duration_ms} ms."
            if last_stmt_type in result_verbs:
                summary_msg += f" Final query returned {len(rows)} row(s)."
        elif last_stmt_type in result_verbs:
            summary_msg = f"Query executed successfully in {duration_ms} ms. Returned {len(rows)} row(s)."
        elif last_stmt_type == 'CREATE':
            label = obj_type.title() if obj_type else 'Object'
            name_str = f" '{obj_name}'" if obj_name else ""
            summary_msg = f"{label}{name_str} successfully created and registered in Database Lab in {duration_ms} ms."
        elif last_stmt_type == 'DROP':
            label = obj_type.title() if obj_type else 'Object'
            name_str = f" '{obj_name}'" if obj_name else ""
            summary_msg = f"{label}{name_str} successfully dropped from Database Lab in {duration_ms} ms."
        else:
            summary_msg = f"Operation successful. Affected {affected} row(s) in {duration_ms} ms."

        cls.log_query_execution(sql_query, execution_mode, customer_id, duration_ms, len(rows) if rows else affected, True)

        return {
            'status': 'success',
            'message': summary_msg,
            'columns': columns,
            'rows': rows,
            'row_count': len(rows),
            'affected_rows': affected,
            'duration_ms': duration_ms,
            'statement_type': last_stmt_type
        }

    @classmethod
    def create_table_from_schema(cls, table_name: str, columns: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Programmatically creates a table given table_name and structured columns."""
        clean_name = re.sub(r'[^a-zA-Z0-9_]', '', table_name).lower().strip()
        if not clean_name:
            return {'status': 'error', 'message': 'Invalid table name.'}
        if clean_name in PROTECTED_CORE_TABLES:
            return {'status': 'error', 'message': f"Cannot create table '{clean_name}': Table name is reserved for core ShopScope application."}

        col_defs = []
        for c in columns:
            col_name = re.sub(r'[^a-zA-Z0-9_]', '', c.get('name', '')).strip()
            if not col_name:
                continue
            c_type = c.get('type', 'VARCHAR(255)').strip()
            is_pk = bool(c.get('is_pk', False))
            nullable = bool(c.get('nullable', True))
            auto_inc = bool(c.get('auto_increment', False))

            parts = [f"`{col_name}`", c_type]
            if is_pk:
                parts.append('PRIMARY KEY')
                if auto_inc:
                    parts.append('AUTO_INCREMENT')
            elif not nullable:
                parts.append('NOT NULL')
            col_defs.append(' '.join(parts))

        if not col_defs:
            return {'status': 'error', 'message': 'No valid columns provided for table creation.'}

        ddl = f"CREATE TABLE `{clean_name}` (\n  " + ",\n  ".join(col_defs) + "\n);"
        res = cls.execute_sql_query(ddl, execution_mode='auto')
        if res.get('status') == 'success':
            SqlSafetyService.register_user_table(clean_name)
        return res

    @classmethod
    def log_query_execution(cls, sql_text: str, mode: str, customer_id: Optional[int],
                            duration_ms: float, rows: int, success: bool, error: Optional[str] = None):
        """Logs query execution to memory buffer and MySQL query_history table if available."""
        record = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'sql': sql_text.strip(),
            'mode': mode,
            'customer_id': customer_id or 1,
            'duration_ms': duration_ms,
            'rows': rows,
            'success': success,
            'error': error or ''
        }
        _QUERY_HISTORY_BUFFER.insert(0, record)
        if len(_QUERY_HISTORY_BUFFER) > 100:
            _QUERY_HISTORY_BUFFER.pop()

    @classmethod
    def get_query_history(cls, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns recorded execution history for SQL Lab."""
        return _QUERY_HISTORY_BUFFER[:limit]

    @classmethod
    def clear_query_history(cls):
        """Clears the query execution history buffer."""
        global _QUERY_HISTORY_BUFFER
        _QUERY_HISTORY_BUFFER.clear()

    @classmethod
    def insert_record(cls, table_name: str, data: Dict[str, Any]) -> Tuple[bool, str]:
        """Inserts a new record into an allowed practice or custom table using parameterized SQL."""
        safe_name = re.sub(r'[^a-zA-Z0-9_]', '', table_name)
        if not SqlSafetyService.is_table_allowed_for_write(safe_name):
            return False, f"Modifications are restricted to practice tables. Table '{safe_name}' is protected."

        schema = cls.get_table_schema(safe_name)
        valid_cols = {c['name'] for c in schema['columns']}
        insert_data = {}
        for k, v in data.items():
            if k in valid_cols and v is not None and str(v).strip() != '':
                insert_data[k] = v

        if not insert_data:
            return False, "No valid non-empty fields provided for insertion."

        cols = list(insert_data.keys())
        vals = list(insert_data.values())

        try:
            with get_db_cursor(commit=True) as cursor:
                placeholders = ", ".join(["%s"] * len(cols))
                col_names = ", ".join([f"`{c}`" for c in cols])
                sql = f"INSERT INTO `{safe_name}` ({col_names}) VALUES ({placeholders});"
                cursor.execute(sql, vals)
                return True, f"Record successfully added to {safe_name}."
        except Exception:
            try:
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                placeholders = ", ".join(["?"] * len(cols))
                col_names = ", ".join([f"`{c}`" for c in cols])
                sql = f"INSERT INTO {safe_name} ({col_names}) VALUES ({placeholders});"
                cursor.execute(sql, vals)
                conn.commit()
                return True, f"Record successfully added to {safe_name} (Showcase Sandbox)."
            except Exception as sql_err:
                return False, f"Insert failed: {str(sql_err)}"

    @classmethod
    def update_record(cls, table_name: str, pk_col: str, pk_val: Any, data: Dict[str, Any]) -> Tuple[bool, str]:
        """Updates a record in an allowed practice or custom table using parameterized SQL."""
        safe_name = re.sub(r'[^a-zA-Z0-9_]', '', table_name)
        if not SqlSafetyService.is_table_allowed_for_write(safe_name):
            return False, f"Modifications are restricted to practice tables. Table '{safe_name}' is protected."

        schema = cls.get_table_schema(safe_name)
        valid_cols = {c['name'] for c in schema['columns']}
        if pk_col not in valid_cols:
            return False, f"Invalid primary key column '{pk_col}'."

        update_data = {k: v for k, v in data.items() if k in valid_cols and k != pk_col}
        if not update_data:
            return False, "No update fields provided."

        cols = list(update_data.keys())
        vals = list(update_data.values())

        try:
            with get_db_cursor(commit=True) as cursor:
                set_clause = ", ".join([f"`{c}` = %s" for c in cols])
                sql = f"UPDATE `{safe_name}` SET {set_clause} WHERE `{pk_col}` = %s;"
                cursor.execute(sql, vals + [pk_val])
                return True, f"Record {pk_val} successfully updated in {safe_name}."
        except Exception:
            try:
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                set_clause = ", ".join([f"`{c}` = ?" for c in cols])
                sql = f"UPDATE {safe_name} SET {set_clause} WHERE {pk_col} = ?;"
                cursor.execute(sql, vals + [pk_val])
                conn.commit()
                return True, f"Record {pk_val} successfully updated in {safe_name} (Showcase Sandbox)."
            except Exception as sql_err:
                return False, f"Update failed: {str(sql_err)}"

    @classmethod
    def delete_record(cls, table_name: str, pk_col: str, pk_val: Any) -> Tuple[bool, str]:
        """Deletes a record from an allowed practice or custom table using parameterized SQL."""
        safe_name = re.sub(r'[^a-zA-Z0-9_]', '', table_name)
        if not SqlSafetyService.is_table_allowed_for_write(safe_name):
            return False, f"Modifications are restricted to practice tables. Table '{safe_name}' is protected."

        schema = cls.get_table_schema(safe_name)
        valid_cols = {c['name'] for c in schema['columns']}
        if pk_col not in valid_cols:
            return False, f"Invalid primary key column '{pk_col}'."

        try:
            with get_db_cursor(commit=True) as cursor:
                sql = f"DELETE FROM `{safe_name}` WHERE `{pk_col}` = %s;"
                cursor.execute(sql, (pk_val,))
                return True, f"Record {pk_val} deleted from {safe_name}."
        except Exception:
            try:
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                sql = f"DELETE FROM {safe_name} WHERE {pk_col} = ?;"
                cursor.execute(sql, (pk_val,))
                conn.commit()
                return True, f"Record {pk_val} deleted from {safe_name} (Showcase Sandbox)."
            except Exception as sql_err:
                return False, f"Delete failed: {str(sql_err)}"

    @classmethod
    def import_csv_to_table(cls, table_name: str, csv_content: str) -> Tuple[bool, str, int]:
        """Validates and imports CSV records into a practice or custom table using transactional batch insert."""
        import csv
        import io
        safe_name = re.sub(r'[^a-zA-Z0-9_]', '', table_name)
        if not SqlSafetyService.is_table_allowed_for_write(safe_name):
            return False, f"CSV import is only permitted into practice tables. Table '{safe_name}' is protected.", 0

        schema = cls.get_table_schema(safe_name)
        valid_cols = {c['name'] for c in schema['columns']}

        f = io.StringIO(csv_content)
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return False, "CSV file is empty or missing a header row.", 0

        import_cols = [c.strip() for c in reader.fieldnames if c.strip() in valid_cols]
        if not import_cols:
            return False, f"No matching column names between CSV headers and table '{safe_name}'.", 0

        rows_to_insert = []
        for r in reader:
            row_vals = []
            for col in import_cols:
                raw_val = r.get(col, '')
                if raw_val is None or str(raw_val).strip() == '':
                    row_vals.append(None)
                else:
                    row_vals.append(str(raw_val).strip())
            rows_to_insert.append(row_vals)

        if not rows_to_insert:
            return False, "CSV contains a header row but 0 data rows.", 0

        try:
            with get_db_cursor(commit=True) as cursor:
                placeholders = ", ".join(["%s"] * len(import_cols))
                col_names = ", ".join([f"`{c}`" for c in import_cols])
                sql = f"INSERT INTO `{safe_name}` ({col_names}) VALUES ({placeholders});"
                cursor.executemany(sql, rows_to_insert)
                return True, f"Successfully imported {len(rows_to_insert)} records into {safe_name}.", len(rows_to_insert)
        except Exception:
            try:
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                placeholders = ", ".join(["?"] * len(import_cols))
                col_names = ", ".join([f"`{c}`" for c in import_cols])
                sql = f"INSERT INTO {safe_name} ({col_names}) VALUES ({placeholders});"
                cursor.executemany(sql, rows_to_insert)
                conn.commit()
                return True, f"Successfully imported {len(rows_to_insert)} records into {safe_name} (Showcase Sandbox).", len(rows_to_insert)
            except Exception as sql_err:
                return False, f"Import failed: {str(sql_err)}", 0
