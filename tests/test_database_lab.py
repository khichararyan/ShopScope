import unittest
import json
import io
from app import create_app
from services.practice_db_service import PracticeDbService
from services.sql_safety_service import SqlSafetyService


class TestDatabaseLab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.client = cls.app.test_client()

    def login_admin(self):
        with self.client.session_transaction() as sess:
            sess['customer_id'] = 1
            sess['email'] = 'admin@shopscope.com'
            sess['full_name'] = 'System Administrator'
            sess['role'] = 'admin'

    def login_regular_customer(self):
        with self.client.session_transaction() as sess:
            sess['customer_id'] = 2
            sess['email'] = 'student@univ.edu'
            sess['full_name'] = 'Rahul Sharma'
            sess['role'] = 'customer'

    def logout(self):
        with self.client.session_transaction() as sess:
            sess.clear()

    # ==========================================
    # 1. Access Control & Authorization Tests
    # ==========================================

    def test_01_unauthenticated_user_redirected_to_login(self):
        self.logout()
        res = self.client.get('/database-lab/sql')
        self.assertEqual(res.status_code, 302)
        self.assertIn('/login', res.location)

    def test_02_regular_customer_denied_access(self):
        self.login_regular_customer()
        res = self.client.get('/database-lab/sql')
        self.assertEqual(res.status_code, 302)
        self.assertIn('/products', res.location)

    def test_03_admin_user_granted_access(self):
        self.login_admin()
        res = self.client.get('/database-lab/sql')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Database Lab', res.data)
        self.assertIn(b'SQL Query Console', res.data)

    def test_04_api_unauthenticated_returns_401(self):
        self.logout()
        res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': 'SELECT 1;'
        })
        self.assertEqual(res.status_code, 401)
        data = res.get_json()
        self.assertEqual(data['status'], 'error')

    def test_05_api_regular_customer_returns_403(self):
        self.login_regular_customer()
        res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': 'SELECT 1;'
        })
        self.assertEqual(res.status_code, 403)
        data = res.get_json()
        self.assertEqual(data['status'], 'error')

    # ==========================================
    # 2. SQL Lab Execution & Safety Tests
    # ==========================================

    def test_06_admin_can_execute_safe_select_query(self):
        self.login_admin()
        res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': 'SELECT dept_id, dept_name, budget FROM practice_departments ORDER BY dept_id ASC;',
            'mode': 'read_only'
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data['status'], 'success')
        self.assertIn('dept_id', data['columns'])
        self.assertIn('dept_name', data['columns'])
        self.assertGreater(data['row_count'], 0)
        self.assertIsInstance(data['duration_ms'], (int, float))

    def test_07_destructive_drop_command_is_blocked(self):
        self.login_admin()
        res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': 'DROP TABLE practice_departments;',
            'mode': 'read_only'
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data['status'], 'error')
        self.assertIn('Prohibited command', data['message'])

    def test_08_destructive_truncate_command_is_blocked(self):
        self.login_admin()
        res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': 'TRUNCATE TABLE products;',
            'mode': 'write_practice'
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data['status'], 'error')
        self.assertIn('Prohibited command', data['message'])

    def test_09_multi_statement_sql_injection_is_blocked(self):
        self.login_admin()
        res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': 'SELECT 1; DROP TABLE customers;',
            'mode': 'read_only'
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data['status'], 'error')
        self.assertIn('Multi-statement', data['message'])

    def test_10_write_to_core_table_is_blocked(self):
        self.login_admin()
        res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': "UPDATE products SET title = 'Malicious Override' WHERE product_id = 1;",
            'mode': 'write_practice'
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data['status'], 'error')
        self.assertIn('restricted to practice tables', data['message'])

    def test_11_write_to_practice_table_in_practice_mode_succeeds(self):
        self.login_admin()
        res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': "UPDATE practice_departments SET budget = 2600000.00 WHERE dept_id = 1;",
            'mode': 'write_practice'
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data['status'], 'success')
        self.assertGreaterEqual(data['affected_rows'], 0)

    # ==========================================
    # 3. Database Explorer & Schema Tests
    # ==========================================

    def test_12_explorer_page_renders_with_schema(self):
        self.login_admin()
        res = self.client.get('/database-lab/explorer?table=practice_employees')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'practice_employees', res.data)
        self.assertIn(b'Schema Definition', res.data)
        self.assertIn(b'Live Record Preview', res.data)

    def test_13_api_tables_returns_list(self):
        self.login_admin()
        res = self.client.get('/database-lab/api/tables')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data['status'], 'success')
        table_names = [t['table_name'] for t in data['tables']]
        self.assertIn('practice_departments', table_names)
        self.assertIn('practice_employees', table_names)

    def test_14_api_table_schema_returns_columns(self):
        self.login_admin()
        res = self.client.get('/database-lab/api/table-schema/practice_students')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data['status'], 'success')
        col_names = [c['name'] for c in data['schema']['columns']]
        self.assertIn('student_id', col_names)
        self.assertIn('full_name', col_names)
        self.assertIn('gpa', col_names)

    # ==========================================
    # 4. Data Manager CRUD Tests
    # ==========================================

    def test_15_data_manager_page_renders(self):
        self.login_admin()
        res = self.client.get('/database-lab/data-manager?table=practice_departments')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Practice Sandbox CRUD', res.data)
        self.assertIn(b'Add New Record', res.data)

    def test_16_data_manager_create_update_delete_cycle(self):
        self.login_admin()
        # 1. Create
        create_res = self.client.post('/database-lab/api/data-manager/create', json={
            'table_name': 'practice_departments',
            'fields': {
                'dept_name': 'Robotics & Automation',
                'location': 'Robotics Wing Block C',
                'budget': 3500000.00
            }
        })
        self.assertEqual(create_res.status_code, 200)
        c_data = create_res.get_json()
        self.assertEqual(c_data['status'], 'success')

        # 2. Update
        update_res = self.client.post('/database-lab/api/data-manager/update', json={
            'table_name': 'practice_departments',
            'pk_col': 'dept_name',
            'pk_val': 'Robotics & Automation',
            'fields': {
                'location': 'Robotics Wing 2nd Floor',
                'budget': 4000000.00
            }
        })
        self.assertEqual(update_res.status_code, 200)
        u_data = update_res.get_json()
        self.assertEqual(u_data['status'], 'success')

        # 3. Delete
        delete_res = self.client.post('/database-lab/api/data-manager/delete', json={
            'table_name': 'practice_departments',
            'pk_col': 'dept_name',
            'pk_val': 'Robotics & Automation'
        })
        self.assertEqual(delete_res.status_code, 200)
        d_data = delete_res.get_json()
        self.assertEqual(d_data['status'], 'success')

    def test_17_data_manager_blocked_on_core_table(self):
        self.login_admin()
        res = self.client.post('/database-lab/api/data-manager/create', json={
            'table_name': 'products',
            'fields': {'title': 'Fake Item'}
        })
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertEqual(data['status'], 'error')
        self.assertIn('protected', data['message'].lower())

    # ==========================================
    # 5. Practice Queries Page & CSV Tools Tests
    # ==========================================

    def test_18_practice_queries_page_renders_categories(self):
        self.login_admin()
        res = self.client.get('/database-lab/practice-queries')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Curated Practice Queries', res.data)
        self.assertIn(b'Basic Queries &amp; Filtering', res.data)
        self.assertIn(b'Relational Joins', res.data)
        self.assertIn(b'Run in SQL Lab', res.data)

    def test_19_csv_tools_page_renders(self):
        self.login_admin()
        res = self.client.get('/database-lab/csv-tools')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Import CSV into Practice Table', res.data)
        self.assertIn(b'Export Table to CSV', res.data)

    def test_20_csv_export_returns_csv_file(self):
        self.login_admin()
        res = self.client.post('/database-lab/api/export-csv', data={
            'export_type': 'table',
            'table_name': 'practice_departments'
        })
        self.assertEqual(res.status_code, 200)
        self.assertIn('text/csv', res.headers.get('Content-Type', ''))
        self.assertIn(b'dept_name', res.data)
        self.assertIn(b'Computer Science', res.data)

    def test_21_csv_import_into_practice_table_succeeds(self):
        self.login_admin()
        csv_data = "dept_name,location,budget\nAerospace Engineering,Aero Lab 1,5000000.00\n"
        data = {
            'table_name': 'practice_departments',
            'file': (io.BytesIO(csv_data.encode('utf-8')), 'test_depts.csv')
        }
        res = self.client.post('/database-lab/api/import-csv', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)
        resp_json = res.get_json()
        self.assertEqual(resp_json['status'], 'success')
        self.assertGreaterEqual(resp_json['count'], 1)

    # ==========================================
    # 6. History and Audit Log Tests
    # ==========================================

    def test_22_history_page_renders_and_clears(self):
        self.login_admin()
        res = self.client.get('/database-lab/history')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'SQL Execution History', res.data)

        # Clear history API
        clear_res = self.client.post('/database-lab/api/clear-history')
        self.assertEqual(clear_res.status_code, 200)
        c_data = clear_res.get_json()
        self.assertEqual(c_data['status'], 'success')

    # ==========================================
    # 7. Views & Triggers Support Tests
    # ==========================================

    def test_23_practice_queries_includes_views_and_triggers(self):
        self.login_admin()
        res = self.client.get('/database-lab/practice-queries')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn('Database Views', html)
        self.assertIn('Database Triggers', html)
        self.assertIn('vw_dept_salary_summary', html)
        self.assertIn('trg_practice_emp_insert', html)

    def test_24_create_or_replace_view_on_practice_and_core_tables(self):
        self.login_admin()
        # Create View on practice tables
        res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': """
                CREATE OR REPLACE VIEW vw_test_emp_dept AS
                SELECT e.emp_id, e.first_name, e.salary, d.dept_name
                FROM practice_employees e
                JOIN practice_departments d ON e.dept_id = d.dept_id;
                SELECT * FROM vw_test_emp_dept ORDER BY emp_id ASC;
            """,
            'mode': 'auto'
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data['status'], 'success')
        self.assertGreater(data['row_count'], 0)
        self.assertIn('dept_name', data['columns'])

        # Create read-only View on core tables (products + categories)
        core_view_res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': """
                CREATE OR REPLACE VIEW vw_test_catalog AS
                SELECT p.product_id, p.title, c.name AS category_name, p.current_price
                FROM products p
                JOIN categories c ON p.category_id = c.category_id;
                SELECT * FROM vw_test_catalog LIMIT 3;
            """,
            'mode': 'auto'
        })
        self.assertEqual(core_view_res.status_code, 200)
        core_data = core_view_res.get_json()
        self.assertEqual(core_data['status'], 'success')
        self.assertEqual(core_data['row_count'], 3)

        # Clean up views
        drop_res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': "DROP VIEW IF EXISTS vw_test_emp_dept; DROP VIEW IF EXISTS vw_test_catalog;",
            'mode': 'auto'
        })
        self.assertEqual(drop_res.get_json()['status'], 'success')

    def test_25_triggers_with_delimiter_and_begin_end_work_end_to_end(self):
        self.login_admin()
        # Test AFTER INSERT trigger + AFTER UPDATE trigger with DELIMITER $$ & IF ... THEN ... END IF
        res = self.client.post('/database-lab/api/execute-sql', json={
            'sql': """
                DELIMITER $$
                DROP TRIGGER IF EXISTS trg_test_emp_audit$$
                CREATE TRIGGER trg_test_emp_audit
                AFTER INSERT ON practice_employees
                FOR EACH ROW
                BEGIN
                    IF NEW.salary > 50000 THEN
                        INSERT INTO practice_audit_log (table_name, action_type, record_ref, details, logged_at)
                        VALUES ('practice_employees', 'TEST_HIRE', NEW.email, CONCAT(NEW.first_name, ' ', NEW.last_name), NOW());
                    END IF;
                END$$
                DELIMITER ;

                DELETE FROM practice_employees WHERE email = 'trigger.test@college.edu';
                INSERT INTO practice_employees (first_name, last_name, email, hire_date, salary, dept_id)
                VALUES ('Trigger', 'Tester', 'trigger.test@college.edu', '2026-03-01', 85000.00, 1);

                SELECT * FROM practice_audit_log WHERE action_type = 'TEST_HIRE' AND record_ref = 'trigger.test@college.edu';
            """,
            'mode': 'auto'
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data['status'], 'success', f"Trigger execution failed: {data}")
        self.assertGreaterEqual(data['row_count'], 1)

        # Clean up test trigger & test row
        self.client.post('/database-lab/api/execute-sql', json={
            'sql': "DROP TRIGGER IF EXISTS trg_test_emp_audit; DELETE FROM practice_employees WHERE email = 'trigger.test@college.edu';",
            'mode': 'auto'
        })

    def test_26_triggers_cannot_attach_to_or_modify_core_tables(self):
        self.login_admin()
        res1 = self.client.post('/database-lab/api/execute-sql', json={
            'sql': "CREATE TRIGGER trg_bad_attach AFTER INSERT ON products FOR EACH ROW BEGIN INSERT INTO practice_audit_log (table_name, action_type) VALUES ('products', 'BAD'); END;",
            'mode': 'auto'
        })
        self.assertEqual(res1.get_json()['status'], 'error')
        self.assertIn('protected core table', res1.get_json()['message'].lower())

        res2 = self.client.post('/database-lab/api/execute-sql', json={
            'sql': "CREATE TRIGGER trg_bad_write AFTER INSERT ON practice_employees FOR EACH ROW BEGIN UPDATE products SET current_price = 1 WHERE product_id = 1; END;",
            'mode': 'auto'
        })
        self.assertEqual(res2.get_json()['status'], 'error')
        self.assertIn('protected core table', res2.get_json()['message'].lower())

    def test_27_show_views_and_show_triggers_commands(self):
        self.login_admin()
        res_views = self.client.post('/database-lab/api/execute-sql', json={
            'sql': "SHOW FULL TABLES WHERE Table_type = 'VIEW';",
            'mode': 'read_only'
        })
        self.assertEqual(res_views.status_code, 200)
        self.assertEqual(res_views.get_json()['status'], 'success')
        self.assertGreater(res_views.get_json()['row_count'], 0)

        res_triggers = self.client.post('/database-lab/api/execute-sql', json={
            'sql': "SHOW TRIGGERS;",
            'mode': 'read_only'
        })
        self.assertEqual(res_triggers.status_code, 200)
        self.assertEqual(res_triggers.get_json()['status'], 'success')
        self.assertGreater(res_triggers.get_json()['row_count'], 0)

        # Explorer also lists Views
        exp_res = self.client.get('/database-lab/explorer?table=vw_dept_salary_summary')
        self.assertEqual(exp_res.status_code, 200)
        self.assertIn(b'Database Views', exp_res.data)
        self.assertIn(b'SQL View', exp_res.data)

    def test_28_preseeded_analytical_views_queryable(self):
        self.login_admin()
        queries = [
            "SELECT category_name, total_products, units_sold, total_revenue FROM vw_category_sales ORDER BY total_revenue DESC;",
            "SELECT category_name, total_products, total_units_sold, total_revenue FROM vw_category_sales ORDER BY total_revenue DESC;",
            "SELECT product_id, title, category_name, min_historical_price, max_historical_price, units_sold FROM vw_product_analytics LIMIT 5;",
            "SELECT order_month, total_orders, total_revenue, average_order_value FROM vw_monthly_order_trends ORDER BY order_month ASC;",
            "SELECT product_id, title, lowest_price, highest_price, price_spread FROM vw_top_volatile_products ORDER BY price_spread DESC;"
        ]
        for q in queries:
            res = self.client.post('/database-lab/api/execute-sql', json={'sql': q, 'mode': 'read_only'})
            self.assertEqual(res.status_code, 200)
            data = res.get_json()
            self.assertEqual(data['status'], 'success', f"Query failed: {q} -> {data}")
            self.assertGreater(data['row_count'], 0, f"Expected rows for: {q}")


if __name__ == '__main__':
    unittest.main()
