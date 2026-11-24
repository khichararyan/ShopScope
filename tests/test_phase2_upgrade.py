"""
Unit and Integration Tests for ShopScope Phase 2:
CSV Upload, File Validation, Automatic Dataset Detection & Data Preview.
"""
import unittest
import os
import io
import json
from app import create_app
from services.csv_detector import CSVDetector

class TestPhase2Upgrade(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.client = self.app.test_client()

    def test_01_csv_detector_on_samples(self):
        """Test CSVDetector accurately infers domain, schema, and column types."""
        samples_dir = os.path.join(self.app.root_path, 'static', 'samples')
        
        # Test sales_data.csv
        sales_path = os.path.join(samples_dir, 'sales_data.csv')
        self.assertTrue(os.path.exists(sales_path), "sales_data.csv must exist in static/samples")
        profile = CSVDetector.profile_dataset(sales_path)
        self.assertEqual(profile['domain']['domain'], 'Sales & E-Commerce')
        self.assertGreaterEqual(profile['health_score'], 90.0)
        self.assertGreater(profile['total_rows'], 50)
        self.assertIn('Revenue', profile['numerical_columns'])
        self.assertIn('Region', profile['categorical_columns'])
        self.assertIn('Date', profile['datetime_columns'])

        # Test student_performance.csv
        student_path = os.path.join(samples_dir, 'student_performance.csv')
        profile_stu = CSVDetector.profile_dataset(student_path)
        self.assertEqual(profile_stu['domain']['domain'], 'Student & Academic Performance')
        self.assertIn('Math_Score', profile_stu['numerical_columns'])

    def test_02_csv_detector_delimiters_and_health(self):
        """Test delimiter sniffing and data health degradation on dirty data."""
        # Clean semicolon-delimited CSV
        semicolon_csv = (
            "id;product_name;price;category\n"
            "1;Widget A;100;Gadgets\n"
            "2;Widget B;200;Gadgets\n"
            "3;Widget C;300;Gadgets\n"
        )
        temp_semi = os.path.join(self.app.root_path, 'uploads', 'temp_semi_test.csv')
        os.makedirs(os.path.dirname(temp_semi), exist_ok=True)
        with open(temp_semi, 'w', encoding='utf-8') as f:
            f.write(semicolon_csv)

        try:
            profile = CSVDetector.profile_dataset(temp_semi)
            self.assertEqual(profile['delimiter'], ';')
            self.assertEqual(profile['total_rows'], 3)
            self.assertEqual(profile['health_score'], 100.0)
        finally:
            if os.path.exists(temp_semi):
                os.remove(temp_semi)

        # Dirty CSV with nulls and duplicates
        dirty_csv = (
            "id,product_name,price,category\n"
            "1,Widget A,,Gadgets\n"
            "1,Widget A,,Gadgets\n"
            "2,Widget B,200,Gadgets\n"
            ",,,\n"
        )
        temp_dirty = os.path.join(self.app.root_path, 'uploads', 'temp_dirty_test.csv')
        with open(temp_dirty, 'w', encoding='utf-8') as f:
            f.write(dirty_csv)

        try:
            profile_dirty = CSVDetector.profile_dataset(temp_dirty)
            self.assertLess(profile_dirty['health_score'], 100.0)
            self.assertGreater(profile_dirty['duplicate_rows'], 0)
        finally:
            if os.path.exists(temp_dirty):
                os.remove(temp_dirty)

    def test_03_upload_page_rendering(self):
        """Test that /csv-analytics/ renders correctly with upload zone and sample cards."""
        res = self.client.get('/csv-analytics/')
        self.assertEqual(res.status_code, 200)
        data = res.get_data(as_text=True)
        self.assertIn("Smart CSV Dataset Analytics", data)
        self.assertIn("dropzoneCard", data)
        self.assertIn("sales_data.csv", data)
        self.assertIn("student_performance.csv", data)

    def test_04_file_validation_reject_invalid(self):
        """Test that non-csv files and empty requests are rejected."""
        # Empty request
        res = self.client.post('/csv-analytics/upload', data={})
        self.assertEqual(res.status_code, 400)
        self.assertIn('No file uploaded', res.get_data(as_text=True))

        # Disallowed extension (.txt)
        data = {
            'file': (io.BytesIO(b"Hello text file"), 'test.txt')
        }
        res = self.client.post('/csv-analytics/upload', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 400)
        self.assertIn('Invalid file format', res.get_data(as_text=True))

    def test_05_valid_upload_workflow(self):
        """Test uploading a valid CSV file via multipart/form-data."""
        csv_content = (
            "order_id,product,revenue,region\n"
            "ORD-001,Laptop,75000,North\n"
            "ORD-002,Mouse,1500,South\n"
            "ORD-003,Keyboard,3500,West\n"
        )
        data = {
            'file': (io.BytesIO(csv_content.encode('utf-8')), 'test_orders.csv')
        }
        res = self.client.post('/csv-analytics/upload', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)
        json_resp = res.get_json()
        self.assertTrue(json_resp['success'])
        self.assertEqual(json_resp['original_name'], 'test_orders.csv')
        self.assertEqual(json_resp['profile']['total_rows'], 3)
        self.assertEqual(json_resp['profile']['total_columns'], 4)

    def test_06_sample_load_workflow(self):
        """Test loading pre-built sample datasets via API."""
        # Invalid sample name
        res = self.client.post('/csv-analytics/sample-load',
                               data=json.dumps({'sample_name': '../../etc/passwd'}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 400)

        # Valid sample load
        res_valid = self.client.post('/csv-analytics/sample-load',
                                     data=json.dumps({'sample_name': 'sales_data.csv'}),
                                     content_type='application/json')
        self.assertEqual(res_valid.status_code, 200)
        json_data = res_valid.get_json()
        self.assertTrue(json_data['success'])
        self.assertEqual(json_data['original_name'], 'sales_data.csv')
        self.assertEqual(json_data['profile']['domain']['domain'], 'Sales & E-Commerce')

        # Check session dataset
        res_session = self.client.get('/csv-analytics/session-dataset')
        self.assertEqual(res_session.status_code, 200)
        self.assertTrue(res_session.get_json()['success'])

    def test_07_download_sample_files(self):
        """Test downloading sample CSV files."""
        res = self.client.get('/csv-analytics/samples/sales_data.csv')
        self.assertEqual(res.status_code, 200)
        self.assertIn('text/csv', res.content_type)

        # Unauthorized sample
        res_bad = self.client.get('/csv-analytics/samples/unauthorized.csv', follow_redirects=True)
        self.assertIn('Requested sample file not found or unauthorized', res_bad.get_data(as_text=True))

    def test_08_clear_session_and_analyze_route(self):
        """Test session dataset persistence, navigation to analyze, and session clearing."""
        # Load sample
        self.client.post('/csv-analytics/sample-load',
                         data=json.dumps({'sample_name': 'student_performance.csv'}),
                         content_type='application/json')

        # Analyze page should load when session is active
        res_analyze = self.client.get('/csv-analytics/analyze')
        self.assertEqual(res_analyze.status_code, 200)
        self.assertIn('student_performance.csv', res_analyze.get_data(as_text=True))

        # Clear session
        res_clear = self.client.post('/csv-analytics/clear-session')
        self.assertEqual(res_clear.status_code, 200)

        # Session dataset should now return 404
        res_empty = self.client.get('/csv-analytics/session-dataset')
        self.assertEqual(res_empty.status_code, 404)

        # Analyze page should redirect to upload with warning
        res_redirect = self.client.get('/csv-analytics/analyze', follow_redirects=True)
        self.assertIn('Please upload or select a CSV dataset first', res_redirect.get_data(as_text=True))

if __name__ == '__main__':
    unittest.main()
