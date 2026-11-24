"""
Unit and Integration Tests for ShopScope Upgrade Phases 3, 4, 5 & 6:
- Statistical Engine & IQR Outlier Diagnostics (Phase 3)
- Interactive Visualizations & Automated Textual Insights (Phase 4)
- Tabular Data Explorer & Date Range Growth Comparison (Phase 5)
- Analysis History, PDF Report Export & CSV Export (Phase 6)
"""
import unittest
import os
import io
import json
import pandas as pd
from app import create_app
from services.csv_detector import CSVDetector
from services.csv_analyzer import CSVAnalyzer
from services.csv_insights import CSVInsights
from services.csv_explorer import CSVExplorer
from services.pdf_generator import PDFReportGenerator

class TestPhase3To6Upgrade(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.client = self.app.test_client()

        # Load sales_data.csv into session for API tests
        self.client.post('/csv-analytics/sample-load',
                         data=json.dumps({'sample_name': 'sales_data.csv'}),
                         content_type='application/json')

    def test_01_statistical_engine_descriptive_stats(self):
        """Test CSVAnalyzer descriptive statistics and IQR outlier detection."""
        sample_path = os.path.join(self.app.root_path, 'static', 'samples', 'sales_data.csv')
        df, _, _ = CSVDetector.load_dataframe(sample_path)

        stats = CSVAnalyzer.get_numerical_statistics(df, 'Revenue')
        self.assertIsNotNone(stats)
        self.assertIn('mean', stats)
        self.assertIn('median', stats)
        self.assertIn('std_dev', stats)
        self.assertIn('iqr', stats)
        self.assertIn('outlier_count', stats)
        self.assertIn('skewness', stats)
        self.assertGreater(stats['mean'], 0)
        self.assertGreaterEqual(stats['outlier_count'], 0)

    def test_02_group_aggregation_and_categorical(self):
        """Test categorical summary and group-by aggregation functions."""
        sample_path = os.path.join(self.app.root_path, 'static', 'samples', 'sales_data.csv')
        df, _, _ = CSVDetector.load_dataframe(sample_path)

        cat_sum = CSVAnalyzer.get_categorical_summary(df, 'Region')
        self.assertEqual(cat_sum['column'], 'Region')
        self.assertGreater(len(cat_sum['top_categories']), 0)

        # Group by sum
        agg_sum = CSVAnalyzer.calculate_group_aggregation(df, 'Region', 'Revenue', 'sum')
        self.assertGreater(len(agg_sum['results']), 0)
        self.assertIn('value', agg_sum['results'][0])
        self.assertIn('percentage', agg_sum['results'][0])

        # Group by mean
        agg_mean = CSVAnalyzer.calculate_group_aggregation(df, 'Region', 'Revenue', 'mean')
        self.assertGreater(len(agg_mean['results']), 0)

    def test_03_correlation_matrix_and_kpis(self):
        """Test Pearson correlation matrix and domain KPIs."""
        sample_path = os.path.join(self.app.root_path, 'static', 'samples', 'sales_data.csv')
        df, _, _ = CSVDetector.load_dataframe(sample_path)

        corr = CSVAnalyzer.calculate_correlation_matrix(df)
        self.assertGreater(len(corr['columns']), 1)
        self.assertEqual(len(corr['matrix']), len(corr['columns']))
        self.assertGreater(len(corr['top_correlations']), 0)

        kpis = CSVAnalyzer.compute_domain_kpis(df, 'Sales & E-Commerce')
        self.assertGreater(len(kpis), 0)
        labels = [k['label'] for k in kpis]
        self.assertIn('Total Gross Revenue', labels)

    def test_04_automated_insights_generation(self):
        """Test synthesis of executive findings and anomaly alerts."""
        sample_path = os.path.join(self.app.root_path, 'static', 'samples', 'sales_data.csv')
        df, _, _ = CSVDetector.load_dataframe(sample_path)
        profile = CSVDetector.profile_dataset(sample_path)

        insights = CSVInsights.generate_insights(df, profile['domain'], profile)
        self.assertGreaterEqual(len(insights), 3)
        types = [i['type'] for i in insights]
        self.assertIn('Data Health & Scope', types)

    def test_05_data_explorer_query_and_pagination(self):
        """Test dataset search, sort, and pagination."""
        sample_path = os.path.join(self.app.root_path, 'static', 'samples', 'sales_data.csv')
        df, _, _ = CSVDetector.load_dataframe(sample_path)

        # Normal pagination
        res1 = CSVExplorer.query_dataset(df, page=1, page_size=10)
        self.assertEqual(len(res1['rows']), 10)
        self.assertEqual(res1['page'], 1)
        self.assertEqual(res1['total_rows'], len(df))

        # Search term filter
        res_search = CSVExplorer.query_dataset(df, search_term='Electronics', page=1, page_size=20)
        self.assertGreater(res_search['total_rows'], 0)
        for r in res_search['rows']:
            self.assertTrue(any('electronics' in str(v).lower() for v in r.values()))

        # Sort descending
        res_sort = CSVExplorer.query_dataset(df, sort_column='Revenue', sort_direction='desc', page=1, page_size=10)
        val1 = float(res_sort['rows'][0]['Revenue'])
        val2 = float(res_sort['rows'][1]['Revenue'])
        self.assertGreaterEqual(val1, val2)

    def test_06_date_range_comparison_growth(self):
        """Test Period 1 vs Period 2 date comparison calculation."""
        sample_path = os.path.join(self.app.root_path, 'static', 'samples', 'sales_data.csv')
        df, _, _ = CSVDetector.load_dataframe(sample_path)

        cmp_res = CSVExplorer.compare_date_ranges(
            df,
            date_col='Date',
            metric_col='Revenue',
            p1_start='2024-01-01',
            p1_end='2024-04-30',
            p2_start='2024-05-01',
            p2_end='2024-08-31'
        )
        self.assertIn('period1', cmp_res)
        self.assertIn('period2', cmp_res)
        self.assertIn('comparison', cmp_res)
        self.assertIn('percentage_change', cmp_res['comparison'])
        self.assertIn('direction', cmp_res['comparison'])

    def test_07_pdf_report_generator_buffer(self):
        """Test ReportLab PDF report generation."""
        sample_path = os.path.join(self.app.root_path, 'static', 'samples', 'sales_data.csv')
        df, _, _ = CSVDetector.load_dataframe(sample_path)
        profile = CSVDetector.profile_dataset(sample_path)

        pdf_buf = PDFReportGenerator.generate_report(df, profile, {'original_name': 'sales_data.csv'})
        pdf_bytes = pdf_buf.getvalue()
        self.assertTrue(pdf_bytes.startswith(b'%PDF'), "PDF output must begin with %PDF header")
        self.assertGreater(len(pdf_bytes), 2000)

    def test_08_api_endpoints_kpis_and_insights(self):
        """Test /csv-analytics/api/kpis and /csv-analytics/api/insights."""
        # KPIs
        res_kpis = self.client.get('/csv-analytics/api/kpis')
        self.assertEqual(res_kpis.status_code, 200)
        self.assertTrue(res_kpis.get_json()['success'])

        # Insights
        res_insights = self.client.get('/csv-analytics/api/insights')
        self.assertEqual(res_insights.status_code, 200)
        self.assertTrue(res_insights.get_json()['success'])

    def test_09_api_endpoints_stats_and_charts(self):
        """Test /csv-analytics/api/stats, /csv-analytics/api/groupby, and /csv-analytics/api/chart-data."""
        # Stats for single column
        res_stats = self.client.post('/csv-analytics/api/stats',
                                     data=json.dumps({'column': 'Revenue'}),
                                     content_type='application/json')
        self.assertEqual(res_stats.status_code, 200)
        self.assertTrue(res_stats.get_json()['success'])
        self.assertIn('stats', res_stats.get_json())

        # Group-by API
        res_group = self.client.post('/csv-analytics/api/groupby',
                                     data=json.dumps({'group_by': 'Region', 'value': 'Revenue', 'agg_func': 'sum'}),
                                     content_type='application/json')
        self.assertEqual(res_group.status_code, 200)
        self.assertTrue(res_group.get_json()['success'])

        # Chart Data Bar
        res_chart = self.client.post('/csv-analytics/api/chart-data',
                                     data=json.dumps({'chart_type': 'bar', 'group_by': 'Region', 'metric': 'Revenue', 'agg_func': 'sum'}),
                                     content_type='application/json')
        self.assertEqual(res_chart.status_code, 200)
        self.assertTrue(res_chart.get_json()['success'])
        self.assertIn('chart', res_chart.get_json())

        # Chart Data Line
        res_line = self.client.post('/csv-analytics/api/chart-data',
                                    data=json.dumps({'chart_type': 'line', 'group_by': 'Date', 'metric': 'Revenue', 'agg_func': 'sum'}),
                                    content_type='application/json')
        self.assertEqual(res_line.status_code, 200)
        self.assertTrue(res_line.get_json()['success'])

        # Chart Data Scatter
        res_scatter = self.client.post('/csv-analytics/api/chart-data',
                                       data=json.dumps({'chart_type': 'scatter', 'metric': 'Revenue', 'secondary_metric': 'Units_Sold'}),
                                       content_type='application/json')
        self.assertEqual(res_scatter.status_code, 200)
        self.assertTrue(res_scatter.get_json()['success'])

    def test_10_explorer_and_date_compare_apis(self):
        """Test /csv-analytics/api/explorer/query and /csv-analytics/api/explorer/compare-dates."""
        res_query = self.client.post('/csv-analytics/api/explorer/query',
                                     data=json.dumps({'search': '', 'page': 1, 'page_size': 15}),
                                     content_type='application/json')
        self.assertEqual(res_query.status_code, 200)
        self.assertTrue(res_query.get_json()['success'])
        self.assertEqual(len(res_query.get_json()['data']['rows']), 15)

        res_cmp = self.client.post('/csv-analytics/api/explorer/compare-dates',
                                   data=json.dumps({
                                       'date_column': 'Date',
                                       'metric_column': 'Revenue',
                                       'p1_start': '2024-01-01',
                                       'p1_end': '2024-05-01',
                                       'p2_start': '2024-05-02',
                                       'p2_end': '2024-09-01'
                                   }),
                                   content_type='application/json')
        self.assertEqual(res_cmp.status_code, 200)
        self.assertTrue(res_cmp.get_json()['success'])

    def test_11_report_exports_and_history(self):
        """Test PDF export, CSV export, and history page."""
        # PDF export
        res_pdf = self.client.get('/csv-analytics/reports/export-pdf')
        self.assertEqual(res_pdf.status_code, 200)
        self.assertEqual(res_pdf.content_type, 'application/pdf')
        self.assertIn('attachment', res_pdf.headers.get('Content-Disposition', ''))

        # Summary CSV export
        res_csv = self.client.get('/csv-analytics/reports/export-summary-csv')
        self.assertEqual(res_csv.status_code, 200)
        self.assertIn('text/csv', res_csv.content_type)
        self.assertIn('Attribute,Count,Mean', res_csv.get_data(as_text=True))

        # History Page
        res_hist = self.client.get('/csv-analytics/history')
        self.assertEqual(res_hist.status_code, 200)
        self.assertIn('Dataset Analysis History', res_hist.get_data(as_text=True))

if __name__ == '__main__':
    unittest.main()
