"""
ShopScope Enhanced Test Suite:
1. Product Link Verification & Multi-Retailer URL Promotion
2. Resilient Smart CSV Ingestion & Formatted Number Parsing (Currency, %, Commas, BOM)
3. Active Dataset Session Recovery across Serverless Restarts
"""
import unittest
import io
import json
import os
from app import create_app
from services.catalog_fallback_service import CatalogFallbackService
from services.csv_detector import CSVDetector
from services.csv_analyzer import CSVAnalyzer
from services.product_link_validator import ProductLinkValidator

class TestCSVAndProductLinksEnhancement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.client = cls.app.test_client()

    def test_01_all_catalog_products_have_active_visitable_urls(self):
        """Verify that every catalog product has a working, safe-to-visit outbound store URL."""
        from services.image_normalizer import normalize_product_dict
        products = CatalogFallbackService.get_products()
        self.assertGreater(len(products), 20)

        for p in products:
            norm = normalize_product_dict(p)
            self.assertTrue(
                norm.get('is_valid_url'),
                f"Product '{norm.get('title')}' should have is_valid_url=True"
            )
            url = norm.get('product_url', '')
            self.assertTrue(
                url.startswith('https://') or url.startswith('http://'),
                f"Product '{norm.get('title')}' has invalid URL: {url}"
            )
            self.assertIn(
                norm.get('link_status'),
                ('verified_exact', 'verified'),
                f"Product '{norm.get('title')}' has status: {norm.get('link_status')}"
            )

    def test_02_product_explorer_renders_working_store_links(self):
        """Verify /products renders active 'Visit Store' links with no broken states."""
        res = self.client.get('/products')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn('Visit Store', html)
        self.assertIn('target="_blank"', html)
        self.assertIn('rel="noopener noreferrer"', html)

    def test_03_product_detail_renders_store_links(self):
        """Verify product detail views (/products/1 and /products/3) render active store links."""
        for pid in [1, 2, 3]:
            res = self.client.get(f'/products/{pid}')
            self.assertEqual(res.status_code, 200)
            html = res.get_data(as_text=True)
            self.assertIn('Visit ', html)
            self.assertIn('target="_blank"', html)

    def test_04_csv_numeric_coercion_currency_and_percentages(self):
        """Verify CSV detector recognizes currency ($ and INR) and percentages as numerical."""
        csv_data = (
            "Transaction ID,Customer Name,Gross Amount,Tax Rate,Net Revenue,Category\n"
            "TRX-001,Alice Smith,\"$1,250.00\",\"18.0%\",\"$1,025.00\",Electronics\n"
            "TRX-002,Bob Jones,\"$2,450.50\",\"12.5%\",\"$2,144.19\",Laptops\n"
            "TRX-003,Charlie Ray,\"$890.00\",\"18.0%\",\"$729.80\",Audio\n"
            "TRX-004,Diana Prince,\"$3,100.00\",\"5.0%\",\"$2,945.00\",Displays\n"
            "TRX-005,Evan Wright,\"$450.25\",\"18.0%\",\"$369.21\",Accessories\n"
        )
        data = {
            'file': (io.BytesIO(csv_data.encode('utf-8')), 'sales_transactions.csv')
        }
        res = self.client.post('/csv-analytics/upload', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)
        resp_json = json.loads(res.get_data(as_text=True))
        self.assertTrue(resp_json['success'])

        profile = resp_json['profile']
        num_cols = profile['numerical_columns']
        self.assertIn('Gross Amount', num_cols)
        self.assertIn('Tax Rate', num_cols)
        self.assertIn('Net Revenue', num_cols)

        # Test API KPIs
        kpi_res = self.client.get('/csv-analytics/api/kpis')
        self.assertEqual(kpi_res.status_code, 200)
        kpi_data = json.loads(kpi_res.get_data(as_text=True))
        self.assertTrue(kpi_data['success'])
        self.assertGreater(len(kpi_data['kpis']), 0)

        # Test API Stats for coerced column
        stats_res = self.client.post('/csv-analytics/api/stats',
                                    data=json.dumps({'column': 'Gross Amount'}),
                                    content_type='application/json')
        self.assertEqual(stats_res.status_code, 200)
        stats_data = json.loads(stats_res.get_data(as_text=True))
        self.assertTrue(stats_data['success'])
        self.assertAlmostEqual(stats_data['stats']['sum'], 8140.75, places=1)
        self.assertAlmostEqual(stats_data['stats']['mean'], 1628.15, places=1)

        # Test API Correlations
        corr_res = self.client.get('/csv-analytics/api/correlations')
        self.assertEqual(corr_res.status_code, 200)
        corr_data = json.loads(corr_res.get_data(as_text=True))
        self.assertTrue(corr_data['success'])
        self.assertGreater(len(corr_data['data']['columns']), 1)

    def test_05_csv_inr_formatted_currency_coercion(self):
        """Verify Indian Rupee (₹ and Rs.) formatted numbers are correctly parsed as numeric."""
        csv_data = (
            "Bill No,Item Name,MRP,Discount,Selling Price\n"
            "B-101,Smartphone,\"₹79,999\",\"10%\",\"₹71,999\"\n"
            "B-102,Headphones,\"₹24,990\",\"15%\",\"₹21,241.50\"\n"
            "B-103,SSD Drive,\"₹8,500\",\"5%\",\"₹8,075\"\n"
            "B-104,Gaming Monitor,\"₹32,000\",\"20%\",\"₹25,600\"\n"
        )
        data = {
            'file': (io.BytesIO(csv_data.encode('utf-8')), 'inr_catalog.csv')
        }
        res = self.client.post('/csv-analytics/upload', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)
        resp_json = json.loads(res.get_data(as_text=True))
        self.assertTrue(resp_json['success'])

        profile = resp_json['profile']
        self.assertIn('MRP', profile['numerical_columns'])
        self.assertIn('Selling Price', profile['numerical_columns'])

    def test_06_empty_csv_returns_actionable_error(self):
        """Verify uploading an empty CSV file returns a 422 error with descriptive message."""
        data = {
            'file': (io.BytesIO(b""), 'empty_file.csv')
        }
        res = self.client.post('/csv-analytics/upload', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 422)
        resp_json = json.loads(res.get_data(as_text=True))
        self.assertFalse(resp_json['success'])
        self.assertIn('empty', resp_json['error'].lower())

    def test_07_bom_and_quoted_header_handling(self):
        """Verify UTF-8 BOM (\ufeff) and quoted headers are cleanly sanitized."""
        csv_data = (
            '\ufeff"Order ID","Customer","Quantity","Unit Price"\n'
            '1001,"Alice",5,12.50\n'
            '1002,"Bob",2,99.00\n'
        )
        data = {
            'file': (io.BytesIO(csv_data.encode('utf-8-sig')), 'bom_data.csv')
        }
        res = self.client.post('/csv-analytics/upload', data=data, content_type='multipart/form-data')
        self.assertEqual(res.status_code, 200)
        resp_json = json.loads(res.get_data(as_text=True))
        self.assertTrue(resp_json['success'])
        cols = [c['name'] for c in resp_json['profile']['columns']]
        self.assertIn('Order ID', cols)
        self.assertFalse(any(c.startswith('\ufeff') for c in cols))

    def test_08_active_dataset_serverless_recovery(self):
        """Verify session recovers sample dataset even if /tmp path is missing."""
        # Load sample
        res = self.client.post('/csv-analytics/sample-load',
                               data=json.dumps({'sample_name': 'sales_data.csv'}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 200)

        # Simulate missing /tmp file by pointing to a non-existent path
        with self.client.session_transaction() as sess:
            sess['active_csv']['file_path'] = '/tmp/non_existent_wiped_container_file.csv'

        # Analyze page should recover and render HTTP 200 instead of failing
        res_analyze = self.client.get('/csv-analytics/analyze')
        self.assertEqual(res_analyze.status_code, 200)
        self.assertIn('sales_data.csv', res_analyze.get_data(as_text=True))

    def test_09_custom_csv_upload_shows_summary_table_and_does_not_revert(self):
        """Tests that custom CSV upload displays summary table and never falls back to sales_data.csv."""
        import io
        custom_csv = (
            "Product,Category,Price,Quantity\n"
            "Widget A,Electronics,299.99,50\n"
            "Widget B,Home,149.50,120\n"
            "Widget C,Electronics,89.00,30\n"
        )
        upload_res = self.client.post(
            '/csv-analytics/upload',
            data={'file': (io.BytesIO(custom_csv.encode('utf-8')), 'my_custom_stock.csv')},
            content_type='multipart/form-data'
        )
        self.assertEqual(upload_res.status_code, 200)
        self.assertEqual(upload_res.get_json()['original_name'], 'my_custom_stock.csv')

        # Visit analyze page: must show custom dataset and Complete Dataset Summary table
        analyze_res = self.client.get('/csv-analytics/analyze')
        self.assertEqual(analyze_res.status_code, 200)
        page_html = analyze_res.get_data(as_text=True)
        self.assertIn('my_custom_stock.csv', page_html)
        self.assertNotIn('sales_data.csv', page_html)
        self.assertIn('Complete Dataset Summary', page_html)
        self.assertIn('Price', page_html)
        self.assertIn('Quantity', page_html)

        # Test restore API
        restore_res = self.client.post(
            '/csv-analytics/api/restore-csv',
            json={'csv_content': custom_csv, 'original_name': 'restored_stock.csv'}
        )
        self.assertEqual(restore_res.status_code, 200)
        self.assertTrue(restore_res.get_json()['success'])

    def test_10_correlation_with_tricky_columns_and_post(self):
        """Tests correlation robustness with BOM, duplicate stripped headers, NaNs, and POST/GET."""
        tricky_csv = (
            "\ufeffCategory;Price; Price ;Discount;Profit\n"
            "Electronics;\"₹1,200.50\";100;10%;420.25\n"
            "Electronics;\"₹2,400.00\";200;15%;890.00\n"
            "Audio;\"₹600.00\";50;5%;180.00\n"
            "Home;\"₹1,800.00\";150;;610.50\n"
            "Home;\"₹3,000.00\";250;20%;1150.00\n"
        )
        res = self.client.post(
            '/csv-analytics/upload',
            data={'file': (io.BytesIO(tricky_csv.encode('utf-8')), 'faculty_tricky.csv')},
            content_type='multipart/form-data'
        )
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertTrue(payload['success'])
        self.assertGreaterEqual(payload['profile']['total_columns'], 5)

        corr_get = self.client.get('/csv-analytics/api/correlations')
        self.assertEqual(corr_get.status_code, 200)
        corr_post = self.client.post('/csv-analytics/api/correlations', json={})
        self.assertEqual(corr_post.status_code, 200)
        corr_data = corr_post.get_json()['data']
        self.assertGreaterEqual(len(corr_data['columns']), 2)
        self.assertGreaterEqual(len(corr_data['top_correlations']), 1)

        analyze_res = self.client.get('/csv-analytics/analyze')
        self.assertEqual(analyze_res.status_code, 200)
        self.assertIn('shopscopeInitialCorrelations', analyze_res.get_data(as_text=True))

        scatter_res = self.client.post(
            '/csv-analytics/api/chart-data',
            json={'chart_type': 'scatter', 'metric': 'Price', 'secondary_metric': 'Profit'}
        )
        self.assertEqual(scatter_res.status_code, 200)
        self.assertTrue(scatter_res.get_json()['success'])

    def test_11_chunked_upload_and_container_miss_409(self):
        """Tests chunked CSV upload assembly and 409 container_miss signal on cold chunk."""
        miss_res = self.client.post(
            '/csv-analytics/api/upload-chunk',
            data={
                'upload_id': 'nonexistent_up_id',
                'chunk_index': '1',
                'total_chunks': '2',
                'chunk': (io.BytesIO(b'a,b\n1,2\n'), 'part1')
            },
            content_type='multipart/form-data'
        )
        self.assertEqual(miss_res.status_code, 409)
        self.assertEqual(miss_res.get_json()['code'], 'container_miss')

        csv_bytes = (
            "Region,Revenue,Units,Cost\n"
            "North,1000,10,600\n"
            "South,2000,20,1100\n"
            "East,1500,15,850\n"
            "West,3000,30,1700\n"
        ).encode('utf-8')
        mid = len(csv_bytes) // 2
        up_id = 'testchunk123'

        c0 = self.client.post(
            '/csv-analytics/api/upload-chunk',
            data={
                'upload_id': up_id,
                'chunk_index': '0',
                'total_chunks': '2',
                'chunk': (io.BytesIO(csv_bytes[:mid]), 'p0')
            },
            content_type='multipart/form-data'
        )
        self.assertEqual(c0.status_code, 200)

        c1 = self.client.post(
            '/csv-analytics/api/upload-chunk',
            data={
                'upload_id': up_id,
                'chunk_index': '1',
                'total_chunks': '2',
                'chunk': (io.BytesIO(csv_bytes[mid:]), 'p1')
            },
            content_type='multipart/form-data'
        )
        self.assertEqual(c1.status_code, 200)

        comp = self.client.post(
            '/csv-analytics/api/upload-complete',
            json={'upload_id': up_id, 'filename': 'chunked_sales.csv', 'total_chunks': 2}
        )
        self.assertEqual(comp.status_code, 200)
        comp_json = comp.get_json()
        self.assertTrue(comp_json['success'])
        self.assertEqual(comp_json['profile']['total_rows'], 4)

    def test_12_stream_summary_ingest_and_analytics_apis(self):
        """Tests serverless browser-stream summary ingestion and downstream APIs."""
        sample_csv = "Dept,Salary,Bonus\nEng,120000,15000\nSales,90000,12000\nHR,75000,5000\n"
        bundle = {
            'file_id': 'stream_test_99',
            'original_name': 'faculty_million_rows.csv',
            'profile': {
                'file_name': 'faculty_million_rows.csv',
                'file_size_bytes': 640000000,
                'total_rows': 1050000,
                'total_columns': 100,
                'health_score': 99.5,
                'completeness_pct': 99.5,
                'domain': {'domain': 'HR & Workforce Analytics', 'icon': 'fa-solid fa-users'},
                'columns': [
                    {'name': 'Dept', 'type': 'categorical', 'missing_count': 0, 'missing_pct': 0, 'unique_count': 3},
                    {'name': 'Salary', 'type': 'numerical', 'missing_count': 0, 'missing_pct': 0, 'unique_count': 500},
                    {'name': 'Bonus', 'type': 'numerical', 'missing_count': 0, 'missing_pct': 0, 'unique_count': 300}
                ],
                'numerical_columns': ['Salary', 'Bonus'],
                'categorical_columns': ['Dept'],
                'datetime_columns': [],
                'preview_rows': []
            },
            'stats_summary': [{
                'column': 'Salary', 'count': 1050000, 'mean': 95000.0, 'median': 90000.0,
                'mode': 90000.0, 'std_dev': 18500.0, 'variance': 342250000.0,
                'min': 50000.0, 'max': 150000.0, 'iqr': 30000.0, 'outlier_count': 0,
                'outlier_percentage': 0.0, 'skewness': 0.25, 'skew_description': 'Symmetric'
            }],
            'cat_summary': [],
            'correlations': {
                'columns': ['Salary', 'Bonus'],
                'matrix': [[1.0, 0.94], [0.94, 1.0]],
                'top_correlations': [{'col1': 'Salary', 'col2': 'Bonus', 'correlation': 0.94, 'strength': 'Strong', 'direction': 'Positive'}],
                'total_numeric_columns': 2
            },
            'kpis': [{'label': 'Total Records', 'value': '1,050,000', 'subtext': 'Streamed', 'icon': 'fa-solid fa-database'}],
            'insights': [{'type': 'Scale', 'badge': 'success', 'icon': 'fa-solid fa-rocket', 'title': '1M+ Rows', 'text': 'OK'}],
            'sample_csv': sample_csv
        }

        ing = self.client.post('/csv-analytics/api/ingest-stream-summary', json=bundle)
        self.assertEqual(ing.status_code, 200)
        ing_json = ing.get_json()
        self.assertTrue(ing_json['success'])
        self.assertIn('column_counts', ing_json['profile'])
        self.assertEqual(ing_json['profile']['column_counts']['numerical'], 2)
        self.assertIn('file_size', ing_json['profile'])
        self.assertIn('memory_usage', ing_json['profile'])

        corr_res = self.client.post('/csv-analytics/api/correlations', json={})
        self.assertEqual(corr_res.status_code, 200)
        self.assertEqual(corr_res.get_json()['data']['top_correlations'][0]['correlation'], 0.94)

        analyze_res = self.client.get('/csv-analytics/analyze')
        self.assertEqual(analyze_res.status_code, 200)
        self.assertIn('faculty_million_rows.csv', analyze_res.get_data(as_text=True))

        csv_export = self.client.get('/csv-analytics/reports/export-summary-csv')
        self.assertEqual(csv_export.status_code, 200)
        self.assertIn('1050000', csv_export.get_data(as_text=True))

    def test_13_streaming_engine_wide_dataset_with_correlations(self):
        """Tests CSVStreamingEngine on a wide 102-column multi-chunk dataset."""
        import tempfile
        import numpy as np
        import pandas as pd
        from services.csv_streaming_engine import CSVStreamingEngine

        rng = np.random.default_rng(42)
        n_rows = 55000
        data_dict = {'segment': np.where(np.arange(n_rows) % 2 == 0, 'Retail', 'Enterprise')}
        base = rng.normal(100, 15, size=n_rows)
        data_dict['metric_0'] = np.round(base, 2)
        data_dict['metric_1'] = np.round(base * 2.5 + rng.normal(0, 2, size=n_rows), 2)
        for i in range(2, 101):
            data_dict[f'metric_{i}'] = np.round(rng.uniform(0, 500, size=n_rows), 2)

        with tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False) as tf:
            tmp_path = tf.name
        try:
            pd.DataFrame(data_dict).to_csv(tmp_path, index=False)
            bundle = CSVStreamingEngine.analyze_csv_file(tmp_path)
            self.assertEqual(bundle['profile']['total_rows'], 55000)
            self.assertEqual(bundle['profile']['total_columns'], 102)
            corr = bundle['correlations']
            self.assertEqual(corr['total_numeric_columns'], 101)
            self.assertEqual(len(corr['columns']), 20)
            top = corr['top_correlations'][0]
            self.assertEqual({top['col1'], top['col2']}, {'metric_0', 'metric_1'})
            self.assertGreater(top['correlation'], 0.95)

            agg = CSVStreamingEngine.streaming_group_aggregation(tmp_path, 'segment', 'metric_0', 'mean')
            self.assertEqual(len(agg['results']), 2)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

if __name__ == '__main__':
    unittest.main()
