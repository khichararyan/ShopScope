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

if __name__ == '__main__':
    unittest.main()
