"""
ShopScope Smart CSV Analytics Blueprint
Handles dataset uploading, intelligent schema detection, statistics,
interactive visualizations, date range comparison, and PDF/CSV reporting.
"""
import os
import io
import csv
import json
import uuid
import shutil
from datetime import datetime
import pandas as pd
from flask import (
    Blueprint, render_template, request, jsonify, session,
    send_from_directory, send_file, current_app, redirect, url_for, flash
)
from werkzeug.utils import secure_filename
from services.csv_detector import CSVDetector
from services.csv_analyzer import CSVAnalyzer
from services.csv_insights import CSVInsights
from services.csv_explorer import CSVExplorer
from services.pdf_generator import PDFReportGenerator
from database.db import get_db_cursor

csv_bp = Blueprint('csv', __name__, url_prefix='/csv-analytics')

ALLOWED_SAMPLES = {
    'sales_data.csv': 'Sales & E-Commerce Dataset',
    'student_performance.csv': 'Student Academic Performance Dataset',
    'employee_attrition.csv': 'Employee HR & Attrition Dataset',
    'finance_transactions.csv': 'Financial Transactions Dataset',
    'attendance_records.csv': 'Attendance & Shift Records'
}

def get_uploads_folder():
    folder = current_app.config.get('UPLOAD_FOLDER')
    if not folder:
        folder = os.path.join('/tmp', 'shopscope_uploads')
    try:
        os.makedirs(folder, exist_ok=True)
    except Exception:
        folder = os.path.join('/tmp', 'shopscope_uploads')
        os.makedirs(folder, exist_ok=True)
    return folder

def get_samples_folder():
    folder = os.path.join(current_app.root_path, 'static', 'samples')
    os.makedirs(folder, exist_ok=True)
    return folder

def is_allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'csv'}

def get_active_dataframe():
    """
    Retrieves active DataFrame from current session if valid.
    Automatically recovers from Vercel serverless container restarts.
    """
    active_dataset = session.get('active_csv')
    if not active_dataset or not isinstance(active_dataset, dict):
        return None, None

    file_path = active_dataset.get('file_path', '')
    # If the file path is missing or inaccessible (e.g. across serverless restarts)
    if not file_path or not os.path.exists(file_path):
        samples_dir = get_samples_folder()
        orig_name = active_dataset.get('original_name', '')
        if orig_name and os.path.exists(os.path.join(samples_dir, orig_name)):
            file_path = os.path.join(samples_dir, orig_name)
            active_dataset['file_path'] = file_path
            session['active_csv'] = active_dataset
        elif os.path.exists(os.path.join(samples_dir, 'sales_data.csv')):
            file_path = os.path.join(samples_dir, 'sales_data.csv')
            active_dataset['file_path'] = file_path
            active_dataset['original_name'] = orig_name or 'sales_data.csv'
            session['active_csv'] = active_dataset
        else:
            return None, None

    try:
        df, _, _ = CSVDetector.load_dataframe(file_path)
        return df, active_dataset
    except Exception as e:
        print(f"[WARN] Failed loading dataframe from {file_path}: {e}")
        return None, None

def log_analysis_history(profile, insights=None, stats=None):
    """Safely records dataset analysis run into MySQL analysis_history table."""
    try:
        customer_id = session.get('user_id')
        session_id = session.get('active_csv', {}).get('file_id', str(uuid.uuid4())[:12])
        filename = profile.get('file_name', 'dataset.csv')
        file_size = profile.get('file_size_bytes', 0)
        rows = profile.get('total_rows', 0)
        cols = profile.get('total_columns', 0)
        domain = profile.get('domain', {}).get('domain', 'General')
        insights_str = json.dumps(insights or [])
        stats_str = json.dumps(stats or {})

        with get_db_cursor(commit=True) as cursor:
            cursor.execute("""
                INSERT INTO analysis_history (
                    customer_id, session_id, filename, file_size_bytes,
                    row_count, column_count, dataset_type, selected_analyses,
                    insights_json, summary_stats_json
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                customer_id, session_id, filename, file_size,
                rows, cols, domain, 'Descriptive, Insights, Charts',
                insights_str, stats_str
            ))
    except Exception as e:
        # Non-fatal log failure
        print(f"[WARN] Failed logging to analysis_history: {e}")

@csv_bp.route('/')
def upload_page():
    """Renders the Smart CSV Analytics drag-and-drop upload interface."""
    active_dataset = session.get('active_csv')
    return render_template('csv/upload.html', active_dataset=active_dataset, samples=ALLOWED_SAMPLES)

@csv_bp.route('/upload', methods=['POST'])
def upload_file():
    """
    Accepts CSV uploads, validates file type & size, saves to uploads/,
    profiles schema, and returns analysis metadata.
    """
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file uploaded'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'}), 400

    if not is_allowed_file(file.filename):
        return jsonify({'success': False, 'error': 'Invalid file format. Only .csv files are supported.'}), 400

    original_name = secure_filename(file.filename) or 'dataset.csv'
    file_id = uuid.uuid4().hex[:12]
    stored_filename = f"{file_id}_{original_name}"
    uploads_dir = get_uploads_folder()
    file_path = os.path.join(uploads_dir, stored_filename)

    try:
        file.save(file_path)
    except Exception as e:
        return jsonify({'success': False, 'error': f'Failed to save file: {str(e)}'}), 500

    try:
        profile = CSVDetector.profile_dataset(file_path)
    except Exception as e:
        if os.path.exists(file_path):
            os.remove(file_path)
        return jsonify({'success': False, 'error': f'Could not process CSV: {str(e)}'}), 422

    session['active_csv'] = {
        'file_id': file_id,
        'stored_filename': stored_filename,
        'original_name': original_name,
        'file_path': file_path,
        'domain': profile['domain']['domain']
    }

    # Log to analysis_history
    log_analysis_history(profile)

    return jsonify({
        'success': True,
        'file_id': file_id,
        'original_name': original_name,
        'profile': profile
    })

@csv_bp.route('/sample-load', methods=['POST'])
def load_sample():
    """
    Loads a pre-built sample CSV dataset from static/samples/ into user session.
    """
    data = request.get_json(silent=True) or {}
    sample_name = data.get('sample_name')

    if not sample_name or sample_name not in ALLOWED_SAMPLES:
        return jsonify({'success': False, 'error': 'Invalid or unsupported sample dataset'}), 400

    samples_dir = get_samples_folder()
    source_path = os.path.join(samples_dir, sample_name)

    if not os.path.exists(source_path):
        return jsonify({'success': False, 'error': 'Sample file not found on server'}), 404

    file_id = f"sample_{uuid.uuid4().hex[:8]}"
    stored_filename = f"{file_id}_{sample_name}"
    uploads_dir = get_uploads_folder()
    dest_path = os.path.join(uploads_dir, stored_filename)

    try:
        shutil.copyfile(source_path, dest_path)
        profile = CSVDetector.profile_dataset(dest_path)
    except Exception as e:
        return jsonify({'success': False, 'error': f'Failed loading sample: {str(e)}'}), 500

    session['active_csv'] = {
        'file_id': file_id,
        'stored_filename': stored_filename,
        'original_name': sample_name,
        'file_path': dest_path,
        'domain': profile['domain']['domain']
    }

    # Log to analysis_history
    log_analysis_history(profile)

    return jsonify({
        'success': True,
        'file_id': file_id,
        'original_name': sample_name,
        'profile': profile
    })

@csv_bp.route('/samples/<filename>')
def download_sample(filename):
    """Safely downloads a sample CSV template for testing."""
    if filename not in ALLOWED_SAMPLES:
        flash('Requested sample file not found or unauthorized.', 'danger')
        return redirect(url_for('csv.upload_page'))

    samples_dir = get_samples_folder()
    return send_from_directory(samples_dir, filename, as_attachment=True)

@csv_bp.route('/session-dataset')
def get_session_dataset():
    """Returns current active dataset schema profile from session."""
    df, active_dataset = get_active_dataframe()
    if df is None or not active_dataset:
        return jsonify({'success': False, 'error': 'No active dataset in session'}), 404

    try:
        profile = CSVDetector.profile_dataset(active_dataset['file_path'])
        return jsonify({'success': True, 'profile': profile, 'dataset_info': active_dataset})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@csv_bp.route('/clear-session', methods=['POST'])
def clear_session_dataset():
    """Clears the currently active CSV dataset from session."""
    active_dataset = session.pop('active_csv', None)
    if active_dataset and os.path.exists(active_dataset.get('file_path', '')):
        try:
            os.remove(active_dataset['file_path'])
        except Exception:
            pass
    return jsonify({'success': True, 'message': 'Dataset session cleared'})

@csv_bp.route('/analyze')
def analyze_page():
    """Renders the analysis selection and statistics dashboard for active dataset."""
    df, active_dataset = get_active_dataframe()
    if df is None:
        flash('Please upload or select a CSV dataset first.', 'warning')
        return redirect(url_for('csv.upload_page'))

    profile = CSVDetector.profile_dataset(active_dataset['file_path'], preview_limit=5)
    return render_template('csv/analyze.html', dataset=active_dataset, profile=profile)

@csv_bp.route('/explorer')
def explorer_page():
    """Renders the full tabular Data Explorer & Date Range Comparison interface."""
    df, active_dataset = get_active_dataframe()
    if df is None:
        flash('Please upload or select a CSV dataset first.', 'warning')
        return redirect(url_for('csv.upload_page'))

    profile = CSVDetector.profile_dataset(active_dataset['file_path'], preview_limit=5)
    return render_template('csv/explorer.html', dataset=active_dataset, profile=profile)

@csv_bp.route('/history')
def history_page():
    """Displays user and session dataset analysis run history from MySQL."""
    customer_id = session.get('user_id')
    history_records = []
    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            if customer_id:
                cursor.execute("""
                    SELECT history_id, filename, file_size_bytes, row_count,
                           column_count, dataset_type, selected_analyses, created_at
                    FROM analysis_history
                    WHERE customer_id = %s OR customer_id IS NULL
                    ORDER BY created_at DESC
                    LIMIT 50
                """, (customer_id,))
            else:
                cursor.execute("""
                    SELECT history_id, filename, file_size_bytes, row_count,
                           column_count, dataset_type, selected_analyses, created_at
                    FROM analysis_history
                    ORDER BY created_at DESC
                    LIMIT 30
                """)
            history_records = cursor.fetchall()
    except Exception as e:
        print(f"[ERROR] Could not fetch analysis_history: {e}")

    return render_template('csv/history.html', history_records=history_records)

@csv_bp.route('/api/kpis')
def api_kpis():
    """Returns domain-specific KPIs for active dataset."""
    df, active_dataset = get_active_dataframe()
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    kpis = CSVAnalyzer.compute_domain_kpis(df, active_dataset['domain'])
    return jsonify({'success': True, 'kpis': kpis})

@csv_bp.route('/api/insights')
def api_insights():
    """Returns automated business insights and anomalies for active dataset."""
    df, active_dataset = get_active_dataframe()
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    profile = CSVDetector.profile_dataset(active_dataset['file_path'], preview_limit=1)
    insights = CSVInsights.generate_insights(df, profile['domain'], profile)
    return jsonify({'success': True, 'insights': insights})

@csv_bp.route('/api/stats', methods=['POST'])
def api_stats():
    """Computes descriptive statistics and IQR outliers for requested column."""
    df, _ = get_active_dataframe()
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    data = request.get_json(silent=True) or {}
    column = data.get('column')

    if column:
        try:
            stats = CSVAnalyzer.get_numerical_statistics(df, column)
            return jsonify({'success': True, 'stats': stats})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 400
    else:
        num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        all_stats = []
        for c in num_cols:
            s = CSVAnalyzer.get_numerical_statistics(df, c)
            if s:
                all_stats.append(s)
        return jsonify({'success': True, 'stats_list': all_stats})

@csv_bp.route('/api/groupby', methods=['POST'])
def api_groupby():
    """Computes group-by aggregations for categorical vs numerical attribute."""
    df, _ = get_active_dataframe()
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    data = request.get_json(silent=True) or {}
    group_col = data.get('group_by')
    val_col = data.get('value')
    agg_func = data.get('agg_func', 'sum')

    if not group_col or not val_col:
        return jsonify({'success': False, 'error': 'Missing group_by or value column'}), 400

    try:
        results = CSVAnalyzer.calculate_group_aggregation(df, group_col, val_col, agg_func)
        return jsonify({'success': True, 'data': results})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@csv_bp.route('/api/correlations')
def api_correlations():
    """Computes Pearson correlation matrix."""
    df, _ = get_active_dataframe()
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    corr_data = CSVAnalyzer.calculate_correlation_matrix(df)
    return jsonify({'success': True, 'data': corr_data})

@csv_bp.route('/api/chart-data', methods=['POST'])
def api_chart_data():
    """
    Returns ready-to-render Chart.js datasets for Bar, Line, Doughnut, and Scatter charts.
    """
    df, _ = get_active_dataframe()
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    data = request.get_json(silent=True) or {}
    chart_type = data.get('chart_type', 'bar').lower()
    group_col = data.get('group_by')
    metric_col = data.get('metric')
    agg_func = data.get('agg_func', 'sum')
    secondary_col = data.get('secondary_metric')

    brand_colors = [
        'rgba(79, 70, 229, 0.85)',
        'rgba(14, 165, 233, 0.85)',
        'rgba(16, 185, 129, 0.85)',
        'rgba(245, 158, 11, 0.85)',
        'rgba(139, 92, 246, 0.85)',
        'rgba(239, 68, 68, 0.85)',
        'rgba(20, 184, 166, 0.85)',
        'rgba(249, 115, 22, 0.85)'
    ]
    border_colors = [c.replace('0.85', '1.0') for c in brand_colors]

    if chart_type == 'scatter':
        if not metric_col or not secondary_col:
            return jsonify({'success': False, 'error': 'Scatter plots require two numerical metrics'}), 400
        
        scatter_df = df[[metric_col, secondary_col]].dropna()
        scatter_points = []
        for _, row in scatter_df.iterrows():
            try:
                x_val = float(row[metric_col])
                y_val = float(row[secondary_col])
                scatter_points.append({'x': round(x_val, 2), 'y': round(y_val, 2)})
            except (ValueError, TypeError):
                continue

        chart_config = {
            'type': 'scatter',
            'data': {
                'datasets': [{
                    'label': f'{metric_col} vs {secondary_col}',
                    'data': scatter_points,
                    'backgroundColor': brand_colors[0],
                    'borderColor': border_colors[0],
                    'pointRadius': 5
                }]
            },
            'options': {
                'scales': {
                    'x': {'title': {'display': True, 'text': metric_col}},
                    'y': {'title': {'display': True, 'text': secondary_col}}
                }
            }
        }
        return jsonify({'success': True, 'chart': chart_config})

    if chart_type == 'line':
        if not group_col or not metric_col:
            return jsonify({'success': False, 'error': 'Line chart requires X-axis and metric column'}), 400
        
        agg = CSVAnalyzer.calculate_group_aggregation(df, group_col, metric_col, agg_func)
        labels = [item['category'] for item in agg['results']]
        values = [item['value'] for item in agg['results']]

        try:
            paired = sorted(zip(labels, values), key=lambda x: str(x[0]))
            labels = [p[0] for p in paired]
            values = [p[1] for p in paired]
        except Exception:
            pass

        chart_config = {
            'type': 'line',
            'data': {
                'labels': labels,
                'datasets': [{
                    'label': f'{agg_func.upper()} of {metric_col}',
                    'data': values,
                    'borderColor': '#4f46e5',
                    'backgroundColor': 'rgba(79, 70, 229, 0.1)',
                    'fill': True,
                    'tension': 0.35,
                    'pointRadius': 4
                }]
            }
        }
        return jsonify({'success': True, 'chart': chart_config})

    # Bar or Doughnut Chart
    if not group_col or not metric_col:
        return jsonify({'success': False, 'error': 'Chart requires category and value columns'}), 400

    agg = CSVAnalyzer.calculate_group_aggregation(df, group_col, metric_col, agg_func)
    top_results = agg['results'][:12]
    labels = [item['category'] for item in top_results]
    values = [item['value'] for item in top_results]

    chart_config = {
        'type': chart_type,
        'data': {
            'labels': labels,
            'datasets': [{
                'label': f'{agg_func.upper()} of {metric_col}',
                'data': values,
                'backgroundColor': brand_colors if chart_type == 'doughnut' else brand_colors[0],
                'borderColor': border_colors if chart_type == 'doughnut' else border_colors[0],
                'borderWidth': 1
            }]
        }
    }
    return jsonify({'success': True, 'chart': chart_config})

@csv_bp.route('/api/explorer/query', methods=['POST'])
def api_explorer_query():
    """Handles tabular data explorer search, filter, sort, and pagination."""
    df, _ = get_active_dataframe()
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    data = request.get_json(silent=True) or {}
    search_term = data.get('search', '')
    sort_column = data.get('sort_column')
    sort_dir = data.get('sort_direction', 'asc')
    page = int(data.get('page', 1))
    page_size = int(data.get('page_size', 20))
    col_filters = data.get('column_filters', {})

    result = CSVExplorer.query_dataset(
        df,
        search_term=search_term,
        sort_column=sort_column,
        sort_direction=sort_dir,
        page=page,
        page_size=page_size,
        column_filters=col_filters
    )

    return jsonify({'success': True, 'data': result})

@csv_bp.route('/api/explorer/compare-dates', methods=['POST'])
def api_compare_dates():
    """Compares metrics between Period 1 and Period 2 for date range analysis."""
    df, _ = get_active_dataframe()
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    data = request.get_json(silent=True) or {}
    date_col = data.get('date_column')
    metric_col = data.get('metric_column')
    p1_start = data.get('p1_start')
    p1_end = data.get('p1_end')
    p2_start = data.get('p2_start')
    p2_end = data.get('p2_end')
    agg_func = data.get('agg_func', 'sum')

    if not all([date_col, metric_col, p1_start, p1_end, p2_start, p2_end]):
        return jsonify({'success': False, 'error': 'Missing required date or metric parameters'}), 400

    try:
        comparison = CSVExplorer.compare_date_ranges(
            df, date_col, metric_col, p1_start, p1_end, p2_start, p2_end, agg_func
        )
        return jsonify({'success': True, 'comparison': comparison})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@csv_bp.route('/reports/export-pdf')
def export_pdf_report():
    """Builds and serves an executive PDF report using ReportLab."""
    df, active_dataset = get_active_dataframe()
    if df is None:
        flash('Please upload or select a CSV dataset first.', 'warning')
        return redirect(url_for('csv.upload_page'))

    profile = CSVDetector.profile_dataset(active_dataset['file_path'])
    pdf_buffer = PDFReportGenerator.generate_report(df, profile, active_dataset)
    
    # Also log report generation to analysis_history
    log_analysis_history(profile)

    filename_clean = secure_filename(active_dataset['original_name'].replace('.csv', ''))
    download_name = f"ShopScope_{filename_clean}_Report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"

    return send_file(
        pdf_buffer,
        mimetype='application/pdf',
        as_attachment=True,
        download_name=download_name
    )

@csv_bp.route('/reports/export-summary-csv')
def export_summary_csv():
    """Exports descriptive statistics summary table as downloadable CSV."""
    df, active_dataset = get_active_dataframe()
    if df is None:
        flash('Please upload or select a CSV dataset first.', 'warning')
        return redirect(url_for('csv.upload_page'))

    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Attribute', 'Count', 'Mean', 'Median', 'Mode', 'Std_Dev', 'Variance', 'Min', 'Max', 'IQR', 'Outlier_Count', 'Outlier_Percentage', 'Skewness', 'Distribution'])

    for c in num_cols:
        st = CSVAnalyzer.get_numerical_statistics(df, c)
        if st:
            writer.writerow([
                st['column'], st['count'], st['mean'], st['median'], st['mode'],
                st['std_dev'], st['variance'], st['min'], st['max'], st['iqr'],
                st['outlier_count'], f"{st['outlier_percentage']}%", st['skewness'], st['skew_description']
            ])

    output.seek(0)
    bytes_io = io.BytesIO(output.getvalue().encode('utf-8'))
    filename_clean = secure_filename(active_dataset['original_name'].replace('.csv', ''))
    
    return send_file(
        bytes_io,
        mimetype='text/csv',
        as_attachment=True,
        download_name=f"ShopScope_{filename_clean}_Summary.csv"
    )
