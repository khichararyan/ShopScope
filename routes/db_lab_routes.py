from functools import wraps
import csv
import io
import re
from datetime import datetime
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, session, flash, jsonify, Response
)
from services.practice_db_service import PracticeDbService, PRACTICE_TABLES_SCHEMA
from services.sql_safety_service import SqlSafetyService, ALLOWED_PRACTICE_TABLES, PROTECTED_CORE_TABLES

db_lab_bp = Blueprint('db_lab', __name__, url_prefix='/database-lab')


def lab_admin_required(f):
    """
    Strict security gate for Database Lab:
    Verifies that the session user is authenticated and holds 'admin' privileges.
    Returns HTTP 403 JSON for API calls and redirects browser requests to admin login.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        is_api = request.path.startswith('/database-lab/api') or request.is_json
        if 'customer_id' not in session:
            if is_api:
                return jsonify({
                    'status': 'error',
                    'message': 'Authentication required. Please log in as an administrator.'
                }), 401
            flash('Database Lab requires administrator authentication.', 'warning')
            return redirect(url_for('auth.login', next=request.url))

        if session.get('role') != 'admin':
            if is_api:
                return jsonify({
                    'status': 'error',
                    'message': 'Access denied: Administrator privileges required for Database Lab.'
                }), 403
            flash('Access denied: Administrator privileges required for Database Lab.', 'error')
            return redirect(url_for('products.product_explorer'))

        return f(*args, **kwargs)
    return decorated_function


# ==========================================
# 1. Main Navigation & SQL Lab
# ==========================================

@db_lab_bp.route('/')
@lab_admin_required
def index():
    """Redirects to SQL Lab workspace."""
    return redirect(url_for('db_lab.sql_lab'))


@db_lab_bp.route('/sql')
@lab_admin_required
def sql_lab():
    """Interactive SQL query execution console."""
    db_status = PracticeDbService.get_database_status()
    all_tables = PracticeDbService.list_all_tables()
    initial_query = request.args.get('q', '').strip()
    return render_template(
        'db_lab/sql_lab.html',
        active_tab='sql',
        db_status=db_status,
        tables=all_tables,
        initial_query=initial_query
    )


@db_lab_bp.route('/api/execute-sql', methods=['POST'])
@lab_admin_required
def api_execute_sql():
    """
    API endpoint: executes an arbitrary SQL statement with strict safety constraints.
    Enforces read_only SELECT vs write_practice modes, statement timeouts, and row caps.
    """
    data = request.get_json(silent=True) or {}
    sql_text = data.get('sql', '').strip()
    mode = data.get('mode', 'read_only')

    if not sql_text:
        return jsonify({
            'status': 'error',
            'message': 'Please provide an SQL query to execute.'
        }), 400

    result = PracticeDbService.execute_sql_query(
        sql_query=sql_text,
        execution_mode=mode,
        customer_id=session.get('customer_id')
    )
    return jsonify(result)


# ==========================================
# 2. Database Explorer
# ==========================================

@db_lab_bp.route('/explorer')
@lab_admin_required
def explorer():
    """Database Schema and Object Inspector."""
    db_status = PracticeDbService.get_database_status()
    tables = PracticeDbService.list_all_tables()
    selected_table = request.args.get('table', 'practice_departments')
    
    # If selected_table doesn't exist, default to first available
    table_names = [t['table_name'] for t in tables]
    if selected_table not in table_names and table_names:
        selected_table = table_names[0]

    schema = PracticeDbService.get_table_schema(selected_table)
    records = PracticeDbService.get_table_records(selected_table, limit=15)

    return render_template(
        'db_lab/explorer.html',
        active_tab='explorer',
        db_status=db_status,
        tables=tables,
        selected_table=selected_table,
        schema=schema,
        records=records
    )


@db_lab_bp.route('/api/tables', methods=['GET'])
@lab_admin_required
def api_list_tables():
    """Returns list of all available tables with category and row count."""
    tables = PracticeDbService.list_all_tables()
    return jsonify({'status': 'success', 'tables': tables})


@db_lab_bp.route('/api/table-schema/<table_name>', methods=['GET'])
@lab_admin_required
def api_table_schema(table_name):
    """Returns schema metadata for a specified table."""
    schema = PracticeDbService.get_table_schema(table_name)
    return jsonify({'status': 'success', 'schema': schema})


@db_lab_bp.route('/api/table-preview/<table_name>', methods=['GET'])
@lab_admin_required
def api_table_preview(table_name):
    """Returns preview rows from a specified table with pagination."""
    limit = min(int(request.args.get('limit', 20)), 100)
    offset = max(int(request.args.get('offset', 0)), 0)
    records = PracticeDbService.get_table_records(table_name, limit=limit, offset=offset)
    return jsonify({'status': 'success', 'data': records})


# ==========================================
# 3. Data Manager (CRUD on Practice Tables)
# ==========================================

@db_lab_bp.route('/data-manager')
@lab_admin_required
def data_manager():
    """Form-based CRUD interface for practice and custom user tables."""
    db_status = PracticeDbService.get_database_status()
    practice_tables = [
        {'name': k, 'description': v['description']}
        for k, v in PRACTICE_TABLES_SCHEMA.items()
    ]
    # Add custom user-created tables so they can be managed via Data Manager forms
    user_tables = SqlSafetyService.get_user_created_tables()
    for ut in sorted(user_tables):
        if ut not in [p['name'] for p in practice_tables]:
            practice_tables.append({
                'name': ut,
                'description': 'User-Created Custom DBMS Demonstration Table'
            })

    allowed_names = [p['name'] for p in practice_tables]
    selected_table = request.args.get('table', 'practice_departments')
    if selected_table not in allowed_names and allowed_names:
        selected_table = allowed_names[0]

    schema = PracticeDbService.get_table_schema(selected_table)
    records = PracticeDbService.get_table_records(selected_table, limit=50)

    return render_template(
        'db_lab/data_manager.html',
        active_tab='data_manager',
        db_status=db_status,
        practice_tables=practice_tables,
        selected_table=selected_table,
        schema=schema,
        records=records
    )


@db_lab_bp.route('/api/create-table', methods=['POST'])
@lab_admin_required
def api_create_table():
    """
    Creates a new custom table via direct DDL SQL or structured column builder.
    """
    data = request.get_json(silent=True) or {}
    raw_sql = data.get('sql', '').strip()

    if raw_sql:
        res = PracticeDbService.execute_sql_query(raw_sql, execution_mode='auto', customer_id=session.get('customer_id'))
        if res.get('status') == 'success':
            for tbl in SqlSafetyService.extract_table_names(raw_sql):
                SqlSafetyService.register_user_table(tbl)
        return jsonify(res)

    table_name = data.get('table_name', '').strip()
    columns = data.get('columns', [])
    if not table_name or not columns:
        return jsonify({'status': 'error', 'message': 'Table name and column definitions are required.'}), 400

    res = PracticeDbService.create_table_from_schema(table_name, columns)
    return jsonify(res)


@db_lab_bp.route('/api/drop-table', methods=['POST'])
@lab_admin_required
def api_drop_table():
    """
    Safely drops a custom user-created table. Core and practice tables are protected.
    """
    data = request.get_json(silent=True) or {}
    table_name = data.get('table_name', '').strip().lower()

    if not table_name:
        return jsonify({'status': 'error', 'message': 'Table name is required.'}), 400

    if table_name in PROTECTED_CORE_TABLES or table_name.startswith('practice_'):
        return jsonify({'status': 'error', 'message': f"Table '{table_name}' is protected and cannot be dropped."}), 400

    sql = f"DROP TABLE IF EXISTS `{table_name}`;"
    res = PracticeDbService.execute_sql_query(sql, execution_mode='auto', customer_id=session.get('customer_id'))
    if res.get('status') == 'success':
        SqlSafetyService.unregister_user_table(table_name)
    return jsonify(res)


@db_lab_bp.route('/api/data-manager/create', methods=['POST'])
@lab_admin_required
def api_data_create():
    """Inserts a new record into an allowed practice table."""
    data = request.get_json(silent=True) or {}
    table_name = data.get('table_name', '').strip()
    fields = data.get('fields', {})

    if not table_name or not fields:
        return jsonify({'status': 'error', 'message': 'Table name and fields are required.'}), 400

    success, message = PracticeDbService.insert_record(table_name, fields)
    status_code = 200 if success else 400
    return jsonify({'status': 'success' if success else 'error', 'message': message}), status_code


@db_lab_bp.route('/api/data-manager/update', methods=['POST'])
@lab_admin_required
def api_data_update():
    """Updates a record in an allowed practice table."""
    data = request.get_json(silent=True) or {}
    table_name = data.get('table_name', '').strip()
    pk_col = data.get('pk_col', '').strip()
    pk_val = data.get('pk_val')
    fields = data.get('fields', {})

    if not table_name or not pk_col or pk_val is None or not fields:
        return jsonify({'status': 'error', 'message': 'Missing required update parameters.'}), 400

    success, message = PracticeDbService.update_record(table_name, pk_col, pk_val, fields)
    status_code = 200 if success else 400
    return jsonify({'status': 'success' if success else 'error', 'message': message}), status_code


@db_lab_bp.route('/api/data-manager/delete', methods=['POST'])
@lab_admin_required
def api_data_delete():
    """Deletes a record from an allowed practice table."""
    data = request.get_json(silent=True) or {}
    table_name = data.get('table_name', '').strip()
    pk_col = data.get('pk_col', '').strip()
    pk_val = data.get('pk_val')

    if not table_name or not pk_col or pk_val is None:
        return jsonify({'status': 'error', 'message': 'Missing required delete parameters.'}), 400

    success, message = PracticeDbService.delete_record(table_name, pk_col, pk_val)
    status_code = 200 if success else 400
    return jsonify({'status': 'success' if success else 'error', 'message': message}), status_code


# ==========================================
# 4. Practice Queries (Academic Showcase)
# ==========================================

@db_lab_bp.route('/practice-queries')
@lab_admin_required
def practice_queries():
    """Pre-built curated DBMS practice queries for viva and classroom demonstrations."""
    db_status = PracticeDbService.get_database_status()
    query_categories = [
        {
            'category': 'Basic Queries & Filtering (WHERE, BETWEEN, LIKE)',
            'description': 'Foundational relational algebra queries selecting attributes and applying boolean predicates.',
            'queries': [
                {
                    'id': 'q1',
                    'title': 'High-Budget Academic Departments',
                    'sql': "SELECT dept_name, location, budget FROM practice_departments WHERE budget >= 1800000.00 ORDER BY budget DESC;",
                    'explanation': 'Retrieves departments with an operational budget equal to or greater than ₹18,00,000, sorted from highest to lowest.'
                },
                {
                    'id': 'q2',
                    'title': 'Honors Students (GPA >= 3.70)',
                    'sql': "SELECT student_id, full_name, major, gpa FROM practice_students WHERE gpa >= 3.70 ORDER BY gpa DESC;",
                    'explanation': 'Demonstrates single-table filtering with decimal comparisons and sorting.'
                },
                {
                    'id': 'q3',
                    'title': 'Recent Faculty Hires',
                    'sql': "SELECT emp_id, first_name, last_name, email, hire_date, salary FROM practice_employees WHERE hire_date >= '2022-01-01' ORDER BY hire_date ASC;",
                    'explanation': 'Demonstrates ISO-8601 date comparisons and attribute projection.'
                }
            ]
        },
        {
            'category': 'Aggregation & Grouping (GROUP BY, HAVING, COUNT, AVG)',
            'description': 'Statistical summary queries computing metrics over partitioned relational groupings.',
            'queries': [
                {
                    'id': 'q4',
                    'title': 'Department Salary Analytics & Headcount',
                    'sql': "SELECT d.dept_name, COUNT(e.emp_id) AS total_faculty, ROUND(AVG(e.salary), 2) AS avg_salary, MAX(e.salary) AS peak_salary FROM practice_departments d LEFT JOIN practice_employees e ON d.dept_id = e.dept_id GROUP BY d.dept_name, d.dept_id ORDER BY avg_salary DESC;",
                    'explanation': 'Computes average and maximum faculty salary per department alongside staff count.'
                },
                {
                    'id': 'q5',
                    'title': 'Departments with Multiple Research Grants (HAVING)',
                    'sql': "SELECT d.dept_name, COUNT(p.project_id) AS project_count, SUM(p.budget) AS total_grant_budget FROM practice_departments d INNER JOIN practice_projects p ON d.dept_id = p.dept_id GROUP BY d.dept_name HAVING COUNT(p.project_id) >= 2;",
                    'explanation': 'Demonstrates post-aggregation filtering using the HAVING clause.'
                },
                {
                    'id': 'q6',
                    'title': 'Student Count by Major & Average GPA',
                    'sql': "SELECT major, COUNT(*) AS student_count, ROUND(AVG(gpa), 2) AS avg_gpa FROM practice_students GROUP BY major HAVING COUNT(*) >= 2 ORDER BY avg_gpa DESC;",
                    'explanation': 'Groups student records by academic major and analyzes average academic performance.'
                }
            ]
        },
        {
            'category': 'Relational Joins (INNER JOIN, LEFT OUTER JOIN)',
            'description': 'Multi-table queries linking normalized entities through foreign key relationships.',
            'queries': [
                {
                    'id': 'q7',
                    'title': 'Employee Directory with Department & Location',
                    'sql': "SELECT e.emp_id, CONCAT(e.first_name, ' ', e.last_name) AS full_name, e.email, e.salary, d.dept_name, d.location FROM practice_employees e INNER JOIN practice_departments d ON e.dept_id = d.dept_id ORDER BY d.dept_name, e.last_name;",
                    'explanation': 'Classic INNER JOIN combining employee profiles with department location and name.'
                },
                {
                    'id': 'q8',
                    'title': 'Student Course Enrollments & Grades',
                    'sql': "SELECT s.full_name AS student_name, s.major, c.course_code, c.course_name, c.credits, en.semester, en.grade FROM practice_enrollments en INNER JOIN practice_students s ON en.student_id = s.student_id INNER JOIN practice_courses c ON en.course_id = c.course_id ORDER BY s.full_name, c.course_code;",
                    'explanation': '3-Table Associative JOIN mapping students to courses through practice_enrollments.'
                },
                {
                    'id': 'q9',
                    'title': 'Department Project Allocations (LEFT JOIN)',
                    'sql': "SELECT d.dept_name, d.budget AS departmental_budget, p.project_name, p.budget AS project_grant FROM practice_departments d LEFT JOIN practice_projects p ON d.dept_id = p.dept_id ORDER BY d.dept_name;",
                    'explanation': 'Demonstrates LEFT OUTER JOIN ensuring departments without active projects are still represented.'
                }
            ]
        },
        {
            'category': 'Nested Subqueries & Set Operators (EXISTS, IN, UNION)',
            'description': 'Advanced relational algebra queries utilizing nested subselects and set union.',
            'queries': [
                {
                    'id': 'q10',
                    'title': 'Faculty Earning Above Campus Average',
                    'sql': "SELECT first_name, last_name, salary FROM practice_employees WHERE salary > (SELECT AVG(salary) FROM practice_employees) ORDER BY salary DESC;",
                    'explanation': 'Subquery in WHERE clause comparing each employee against dynamic campus-wide average.'
                },
                {
                    'id': 'q11',
                    'title': 'Departments with Major Research Grants (EXISTS)',
                    'sql': "SELECT dept_name, budget FROM practice_departments d WHERE EXISTS (SELECT 1 FROM practice_projects p WHERE p.dept_id = d.dept_id AND p.budget >= 500000.00);",
                    'explanation': 'Correlated subquery with EXISTS operator identifying departments hosting high-value research.'
                },
                {
                    'id': 'q12',
                    'title': 'Unified Campus Email Directory (UNION)',
                    'sql': "SELECT 'Faculty/Staff' AS role_type, CONCAT(first_name, ' ', last_name) AS person_name, email FROM practice_employees UNION SELECT 'Student' AS role_type, full_name AS person_name, email FROM practice_students ORDER BY person_name ASC;",
                    'explanation': 'Set operation UNION combining student and employee entities into a unified address list.'
                }
            ]
        },
        {
            'category': 'Database Views (CREATE OR REPLACE VIEW, Virtual Tables)',
            'description': 'Virtual relational tables encapsulating complex multi-table joins, aggregations, and read-only analytics.',
            'queries': [
                {
                    'id': 'q13',
                    'title': 'Create & Query Department Salary Summary View',
                    'sql': "CREATE OR REPLACE VIEW vw_dept_salary_summary AS\nSELECT d.dept_id, d.dept_name, d.location, d.budget AS dept_budget,\n       COUNT(e.emp_id) AS total_staff,\n       ROUND(COALESCE(AVG(e.salary), 0), 2) AS avg_salary,\n       ROUND(COALESCE(MAX(e.salary), 0), 2) AS max_salary\nFROM practice_departments d\nLEFT JOIN practice_employees e ON d.dept_id = e.dept_id\nGROUP BY d.dept_id, d.dept_name, d.location, d.budget;\n\nSELECT * FROM vw_dept_salary_summary ORDER BY avg_salary DESC;",
                    'explanation': 'Creates (or replaces) a reusable departmental analytics View joining departments and employees, then queries it like a regular table.'
                },
                {
                    'id': 'q14',
                    'title': 'Create & Query Student Honor Roll View',
                    'sql': "CREATE OR REPLACE VIEW vw_honor_students AS\nSELECT s.student_id, s.full_name, s.major, s.gpa,\n       COUNT(en.enrollment_id) AS enrolled_courses\nFROM practice_students s\nLEFT JOIN practice_enrollments en ON s.student_id = en.student_id\nWHERE s.gpa >= 3.70\nGROUP BY s.student_id, s.full_name, s.major, s.gpa;\n\nSELECT * FROM vw_honor_students ORDER BY gpa DESC;",
                    'explanation': 'Filters high-achieving students (GPA >= 3.70) and aggregates their enrolled course count into a virtual View.'
                },
                {
                    'id': 'q15',
                    'title': 'Query Category Sales Analytical View (vw_category_sales)',
                    'sql': "SELECT category_name, total_products, units_sold, total_revenue\nFROM vw_category_sales\nORDER BY total_revenue DESC;",
                    'explanation': 'Queries the pre-built ShopScope analytical View vw_category_sales to summarize product counts, units sold, and revenue by category.'
                },
                {
                    'id': 'q15b',
                    'title': 'Query Top Volatile Products & Product Analytics Views',
                    'sql': "SELECT product_id, title, category_name, current_price, lowest_price, highest_price, price_spread\nFROM vw_top_volatile_products\nORDER BY price_spread DESC;",
                    'explanation': 'Queries vw_top_volatile_products to isolate products with the widest historical price swings.'
                },
                {
                    'id': 'q15c',
                    'title': 'Create & Query Core Product Price Overview View',
                    'sql': "CREATE OR REPLACE VIEW vw_product_price_overview AS\nSELECT p.product_id, p.title, c.name AS category_name,\n       p.current_price, p.rating_rate, p.stock_quantity\nFROM products p\nINNER JOIN categories c ON p.category_id = c.category_id;\n\nSELECT * FROM vw_product_price_overview ORDER BY rating_rate DESC LIMIT 10;",
                    'explanation': 'Demonstrates creating a safe read-only analytical View over core ShopScope tables (products + categories).'
                },
                {
                    'id': 'q16',
                    'title': 'Inspect All Database Views (SHOW FULL TABLES)',
                    'sql': "SHOW FULL TABLES WHERE Table_type = 'VIEW';",
                    'explanation': 'Lists all virtual Views currently registered in the active database schema.'
                }
            ]
        },
        {
            'category': 'Database Triggers (AFTER INSERT, AFTER UPDATE, Validation)',
            'description': 'Event-driven procedural rules that fire automatically on INSERT or UPDATE to maintain audit trails and enforce data integrity.',
            'queries': [
                {
                    'id': 'q17',
                    'title': 'New Hire Audit Trigger (AFTER INSERT)',
                    'sql': "CREATE TABLE IF NOT EXISTS practice_audit_log (\n    log_id INT PRIMARY KEY AUTO_INCREMENT,\n    table_name VARCHAR(64) NOT NULL,\n    action_type VARCHAR(30) NOT NULL,\n    record_ref VARCHAR(100),\n    details VARCHAR(255),\n    logged_at DATETIME DEFAULT CURRENT_TIMESTAMP\n);\n\nDROP TRIGGER IF EXISTS trg_practice_emp_insert;\nCREATE TRIGGER trg_practice_emp_insert\nAFTER INSERT ON practice_employees\nFOR EACH ROW\nBEGIN\n    INSERT INTO practice_audit_log (table_name, action_type, record_ref, details, logged_at)\n    VALUES ('practice_employees', 'NEW_HIRE', NEW.email, CONCAT(NEW.first_name, ' ', NEW.last_name), NOW());\nEND;\n\nDELETE FROM practice_employees WHERE email = 'neha.verma@college.edu';\nINSERT INTO practice_employees (first_name, last_name, email, hire_date, salary, dept_id)\nVALUES ('Neha', 'Verma', 'neha.verma@college.edu', '2026-01-15', 82000.00, 1);\n\nSELECT * FROM practice_audit_log ORDER BY log_id DESC LIMIT 5;",
                    'explanation': 'Creates an AFTER INSERT trigger on practice_employees that automatically records every new faculty hire into practice_audit_log.'
                },
                {
                    'id': 'q18',
                    'title': 'Conditional Salary Change Audit Trigger (AFTER UPDATE + DELIMITER)',
                    'sql': "DELIMITER $$\nDROP TRIGGER IF EXISTS trg_practice_emp_salary_audit$$\nCREATE TRIGGER trg_practice_emp_salary_audit\nAFTER UPDATE ON practice_employees\nFOR EACH ROW\nBEGIN\n    IF OLD.salary != NEW.salary THEN\n        INSERT INTO practice_audit_log (table_name, action_type, record_ref, details, logged_at)\n        VALUES ('practice_employees', 'SALARY_UPDATE', CONCAT('emp_id=', NEW.emp_id), CONCAT(OLD.salary, ' -> ', NEW.salary), NOW());\n    END IF;\nEND$$\nDELIMITER ;\n\nUPDATE practice_employees SET salary = salary + 2500.00 WHERE emp_id = 104;\nSELECT * FROM practice_audit_log WHERE action_type = 'SALARY_UPDATE' ORDER BY log_id DESC LIMIT 5;",
                    'explanation': 'Demonstrates MySQL DELIMITER syntax and conditional OLD vs NEW comparison inside an AFTER UPDATE trigger.'
                },
                {
                    'id': 'q19',
                    'title': 'Budget Integrity Validation Trigger (BEFORE INSERT + SIGNAL)',
                    'sql': "DROP TRIGGER IF EXISTS trg_validate_dept_budget;\nCREATE TRIGGER trg_validate_dept_budget\nBEFORE INSERT ON practice_departments\nFOR EACH ROW\nBEGIN\n    IF NEW.budget < 0 THEN\n        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Department budget cannot be negative';\n    END IF;\nEND;\n\nSHOW TRIGGERS;",
                    'explanation': 'Creates a BEFORE INSERT constraint trigger that aborts inserts with negative department budgets, then displays registered triggers.'
                },
                {
                    'id': 'q20',
                    'title': 'Inspect Active Triggers (SHOW TRIGGERS)',
                    'sql': "SHOW TRIGGERS;",
                    'explanation': 'Displays all currently active triggers, their target tables, and trigger definitions.'
                }
            ]
        }
    ]

    total_queries = sum(len(cat['queries']) for cat in query_categories)

    return render_template(
        'db_lab/practice_queries.html',
        active_tab='practice_queries',
        db_status=db_status,
        categories=query_categories,
        total_queries=total_queries
    )


# ==========================================
# 5. CSV Import & Export Tools
# ==========================================

@db_lab_bp.route('/csv-tools')
@lab_admin_required
def csv_tools():
    """CSV Import and Export Hub for practice tables."""
    db_status = PracticeDbService.get_database_status()
    practice_tables = [
        {'name': k, 'description': v['description']}
        for k, v in PRACTICE_TABLES_SCHEMA.items()
    ]
    return render_template(
        'db_lab/csv_tools.html',
        active_tab='csv_tools',
        db_status=db_status,
        practice_tables=practice_tables
    )


@db_lab_bp.route('/api/import-csv', methods=['POST'])
@lab_admin_required
def api_import_csv():
    """Uploads and imports a CSV file into a designated practice table."""
    table_name = request.form.get('table_name', '').strip()
    if not table_name:
        return jsonify({'status': 'error', 'message': 'Target practice table must be selected.'}), 400

    if 'file' not in request.files:
        return jsonify({'status': 'error', 'message': 'No CSV file uploaded.'}), 400

    csv_file = request.files['file']
    if csv_file.filename == '':
        return jsonify({'status': 'error', 'message': 'Selected file has an empty name.'}), 400

    try:
        content = csv_file.read().decode('utf-8', errors='replace')
        success, message, count = PracticeDbService.import_csv_to_table(table_name, content)
        status_code = 200 if success else 400
        return jsonify({'status': 'success' if success else 'error', 'message': message, 'count': count}), status_code
    except Exception as e:
        return jsonify({'status': 'error', 'message': f"Failed to process CSV file: {str(e)}"}), 500


@db_lab_bp.route('/api/export-csv', methods=['POST'])
@lab_admin_required
def api_export_csv():
    """Exports either a specified table or SQL query results as a downloadable CSV."""
    export_type = request.form.get('export_type', 'table')
    
    if export_type == 'table':
        table_name = request.form.get('table_name', 'practice_departments').strip()
        data = PracticeDbService.get_table_records(table_name, limit=5000)
        columns = data.get('columns', [])
        rows = data.get('rows', [])
        filename = f"{table_name}_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    else:
        sql = request.form.get('sql', '').strip()
        if not sql:
            return jsonify({'status': 'error', 'message': 'SQL query is required for query export.'}), 400
        result = PracticeDbService.execute_sql_query(sql, execution_mode='read_only')
        if result['status'] != 'success':
            return jsonify({'status': 'error', 'message': result['message']}), 400
        columns = result.get('columns', [])
        rows = result.get('rows', [])
        filename = f"query_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(columns)
    for r in rows:
        writer.writerow([r.get(c, '') for c in columns])

    csv_bytes = output.getvalue().encode('utf-8')
    return Response(
        csv_bytes,
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
            "Content-Type": "text/csv; charset=utf-8"
        }
    )


# ==========================================
# 6. Query History & Audit Log
# ==========================================

@db_lab_bp.route('/history')
@lab_admin_required
def query_history():
    """Audit log of executed queries."""
    db_status = PracticeDbService.get_database_status()
    history = PracticeDbService.get_query_history(limit=50)
    return render_template(
        'db_lab/history.html',
        active_tab='history',
        db_status=db_status,
        history=history
    )


@db_lab_bp.route('/api/clear-history', methods=['POST'])
@lab_admin_required
def api_clear_history():
    """Clears query execution history buffer."""
    PracticeDbService.clear_query_history()
    return jsonify({'status': 'success', 'message': 'Query execution history cleared.'})
