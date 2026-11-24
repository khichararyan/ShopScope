import os
import sys
import re

# Ensure project root is in sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import mysql.connector
from config import Config
from database.db import check_mysql_connection

def split_sql_statements(content):
    """
    Splits standard SQL file into executable statements, stripping comments.
    """
    lines = []
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith('--') or stripped.startswith('#'):
            continue
        lines.append(line)
    clean_sql = '\n'.join(lines)
    
    raw_statements = clean_sql.split(';')
    statements = []
    for stmt in raw_statements:
        s = stmt.strip()
        if s:
            statements.append(s)
    return statements

def execute_sql_file(cursor, file_path):
    """
    Executes a standard SQL file (like schema.sql).
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    statements = split_sql_statements(content)
    for stmt in statements:
        if stmt:
            cursor.execute(stmt)

def execute_triggers_and_views(cursor, file_path):
    """
    Executes triggers_and_views.sql. Handles views, triggers, and stored procedures
    by separating DELIMITER $$ blocks from standard semicolon-delimited statements.
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    content = content.replace('\r\n', '\n')

    # Remove comments
    lines = []
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith('--') or stripped.startswith('#'):
            continue
        lines.append(line)
    clean_text = '\n'.join(lines)

    # Separate DELIMITER $$ ... $$ DELIMITER ; blocks
    pattern = r'DELIMITER\s+\$\$(.*?)\$\$[\s]*DELIMITER\s+;'
    executable_statements = []
    last_end = 0

    for match in re.finditer(pattern, clean_text, re.DOTALL | re.IGNORECASE):
        pre_text = clean_text[last_end:match.start()].strip()
        if pre_text:
            for s in pre_text.split(';'):
                if s.strip():
                    executable_statements.append(s.strip())
        
        block_body = match.group(1).strip()
        if block_body:
            executable_statements.append(block_body)
        last_end = match.end()

    post_text = clean_text[last_end:].strip()
    if post_text:
        for s in post_text.split(';'):
            if s.strip():
                executable_statements.append(s.strip())

    for stmt in executable_statements:
        if stmt:
            cursor.execute(stmt)

def initialize_database():
    """
    Initializes the database, runs schema.sql and triggers_and_views.sql safely.
    Preserves all existing databases.
    """
    print("=" * 60)
    print("ShopScope Database Initialization")
    print("=" * 60)

    # 1. Check connection
    success, message = check_mysql_connection()
    if not success:
        print(f"[ERROR] Could not connect to MySQL server:\n{message}")
        print("\nPlease verify:")
        print("1. MySQL server is running on the configured host/port.")
        print("2. Environment variables in .env (DB_HOST, DB_USER, DB_PASSWORD, DB_PORT) are correct.")
        return False

    print(f"[OK] {message}")

    base_dir = os.path.dirname(os.path.abspath(__file__))
    schema_path = os.path.join(base_dir, 'schema.sql')
    triggers_views_path = os.path.join(base_dir, 'triggers_and_views.sql')

    # Connect to MySQL (without selecting DB first)
    conn = mysql.connector.connect(**Config.get_db_config(include_db=False))
    cursor = conn.cursor()

    try:
        # Create database if not exists
        db_name = Config.DB_NAME
        print(f"[INFO] Ensuring database '{db_name}' exists...")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
        cursor.execute(f"USE `{db_name}`;")
        print(f"[OK] Using database '{db_name}'.")

        # Execute schema.sql
        print(f"[INFO] Executing schema.sql...")
        execute_sql_file(cursor, schema_path)
        print("[OK] All tables and indexes created successfully.")

        # Execute triggers_and_views.sql
        print(f"[INFO] Executing triggers, views, and stored procedures...")
        execute_triggers_and_views(cursor, triggers_views_path)
        print("[OK] Triggers, analytical views, and stored procedures created successfully.")

        conn.commit()
        print("\n[SUCCESS] Database initialization completed successfully!")
        return True

    except Exception as e:
        conn.rollback()
        print(f"[ERROR] Database initialization failed: {e}")
        return False
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    initialize_database()
