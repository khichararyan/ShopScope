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
import numpy as np
from flask import (
    Blueprint, render_template, request, jsonify, session,
    send_from_directory, send_file, current_app, redirect, url_for, flash
)
from werkzeug.utils import secure_filename
from services.csv_detector import CSVDetector
from services.csv_analyzer import CSVAnalyzer
from services.csv_insights import CSVInsights
from services.csv_explorer import CSVExplorer
from services.csv_streaming_engine import CSVStreamingEngine
from services.pdf_generator import PDFReportGenerator
from database.db import get_db_cursor
import zlib
import base64

csv_bp = Blueprint('csv', __name__, url_prefix='/csv-analytics')

ALLOWED_SAMPLES = {
    'sales_data.csv': 'Sales & E-Commerce Dataset',
    'student_performance.csv': 'Student Academic Performance Dataset',
    'employee_attrition.csv': 'Employee HR & Attrition Dataset',
    'finance_transactions.csv': 'Financial Transactions Dataset',
    'attendance_records.csv': 'Attendance & Shift Records'
}

# In-memory uploaded dataset content & streaming bundle caches
_UPLOADED_CSV_CACHE = {}
_STREAM_BUNDLES_CACHE = {}

STREAMING_THRESHOLD_BYTES = 4 * 1024 * 1024  # 4 MB -> switch to streaming chunked Pandas/NumPy engine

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

def _get_active_stream_bundle():
    """Returns precomputed streaming analytics bundle for active session dataset if present."""
    active_dataset = session.get('active_csv')
    if not active_dataset or not isinstance(active_dataset, dict):
        return None
    file_id = active_dataset.get('file_id', '')
    if file_id and file_id in _STREAM_BUNDLES_CACHE:
        return _STREAM_BUNDLES_CACHE[file_id]

    file_path = active_dataset.get('file_path', '')
    if file_path and os.path.exists(file_path):
        try:
            if active_dataset.get('is_streaming_large') or os.path.getsize(file_path) > STREAMING_THRESHOLD_BYTES:
                bundle = CSVStreamingEngine.analyze_csv_file(file_path)
                bundle['full_file_path'] = file_path
                _STREAM_BUNDLES_CACHE[file_id] = bundle
                return bundle
        except Exception as e:
            print(f"[WARN] Lazy streaming analysis failed: {e}")
    return None


def _finalize_uploaded_file(file_path, file_id, original_name):
    """
    Profiles a saved CSV file on disk (streaming via CSVStreamingEngine if large),
    populates caches and session state, and returns (profile, error_msg, status_code).
    """
    file_size = os.path.getsize(file_path)
    is_large = file_size > STREAMING_THRESHOLD_BYTES

    try:
        if is_large:
            bundle = CSVStreamingEngine.analyze_csv_file(file_path)
            bundle['full_file_path'] = file_path
            _STREAM_BUNDLES_CACHE[file_id] = bundle
            profile = bundle['profile']
            sample_csv_text = bundle['sample_df'].head(500).to_csv(index=False)
            _UPLOADED_CSV_CACHE[file_id] = {
                'filename': original_name,
                'content': sample_csv_text,
                'file_path': file_path
            }
            csv_b64 = None
        else:
            profile = CSVDetector.profile_dataset(file_path)
            # Check if row count * cols is still huge despite small compressed bytes
            if profile.get('total_rows', 0) > 50_000:
                bundle = CSVStreamingEngine.analyze_csv_file(file_path)
                bundle['full_file_path'] = file_path
                _STREAM_BUNDLES_CACHE[file_id] = bundle
                profile = bundle['profile']
                is_large = True

            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                csv_text = f.read() if file_size <= 2 * 1024 * 1024 else f.read(512 * 1024)
            _UPLOADED_CSV_CACHE[file_id] = {
                'filename': original_name,
                'content': csv_text,
                'file_path': file_path
            }
            csv_b64 = None
            if file_size <= 32 * 1024:
                try:
                    compressed = zlib.compress(csv_text.encode('utf-8'))
                    if len(compressed) <= 3500:
                        csv_b64 = base64.b64encode(compressed).decode('ascii')
                except Exception:
                    pass
    except Exception as e:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
        return None, f'Could not process CSV: {str(e)}', 422

    stored_filename = os.path.basename(file_path)
    session['active_csv'] = {
        'file_id': file_id,
        'stored_filename': stored_filename,
        'original_name': original_name,
        'file_path': file_path,
        'domain': profile['domain']['domain'],
        'is_sample': False,
        'is_streaming_large': is_large,
        'csv_b64_zlib': csv_b64,
        'rows': profile.get('total_rows', 0),
        'columns': profile.get('total_columns', 0),
        'health_score': profile.get('health_score', 100.0)
    }

    log_analysis_history(profile)
    return profile, None, 200


def get_active_dataframe():
    """
    Retrieves active DataFrame from current session if valid.
    For massive streamed datasets, returns the stratified sample DataFrame in O(1) memory.
    Automatically recovers from Vercel serverless container restarts without
    overwriting custom uploaded datasets with preloaded samples.
    """
    active_dataset = session.get('active_csv')
    if not active_dataset or not isinstance(active_dataset, dict):
        return None, None

    file_id = active_dataset.get('file_id', '')
    if file_id and file_id in _STREAM_BUNDLES_CACHE:
        return _STREAM_BUNDLES_CACHE[file_id]['sample_df'], active_dataset

    file_path = active_dataset.get('file_path', '')
    orig_name = active_dataset.get('original_name', '')
    is_sample = active_dataset.get('is_sample', False)

    # If the file path is missing or inaccessible on disk (e.g. across serverless restarts)
    if not file_path or not os.path.exists(file_path):
        uploads_dir = get_uploads_folder()
        clean_name = secure_filename(orig_name) or 'dataset.csv'
        rebuilt_path = os.path.join(uploads_dir, f"{file_id}_{clean_name}") if file_id else os.path.join(uploads_dir, clean_name)

        # 1. Check in-memory uploaded cache
        if file_id and file_id in _UPLOADED_CSV_CACHE:
            try:
                cached_text = _UPLOADED_CSV_CACHE[file_id].get('content', '')
                if cached_text:
                    with open(rebuilt_path, 'w', encoding='utf-8') as f:
                        f.write(cached_text)
                    file_path = rebuilt_path
                    active_dataset['file_path'] = file_path
                    session['active_csv'] = active_dataset
            except Exception as e:
                print(f"[WARN] Failed restoring from in-memory cache: {e}")

        # 2. Check if compressed content is in session
        if (not file_path or not os.path.exists(file_path)) and active_dataset.get('csv_b64_zlib'):
            try:
                decompressed = zlib.decompress(base64.b64decode(active_dataset['csv_b64_zlib'])).decode('utf-8')
                with open(rebuilt_path, 'w', encoding='utf-8') as f:
                    f.write(decompressed)
                file_path = rebuilt_path
                active_dataset['file_path'] = file_path
                session['active_csv'] = active_dataset
            except Exception as e:
                print(f"[WARN] Failed restoring from session zlib: {e}")

        # 3. Check samples folder if explicitly a sample dataset
        samples_dir = get_samples_folder()
        if (not file_path or not os.path.exists(file_path)) and is_sample:
            if orig_name and os.path.exists(os.path.join(samples_dir, orig_name)):
                file_path = os.path.join(samples_dir, orig_name)
                active_dataset['file_path'] = file_path
                session['active_csv'] = active_dataset

        # 4. Fallback ONLY if dataset was explicitly a sample or completely uninitialized
        if not file_path or not os.path.exists(file_path):
            if is_sample or (not orig_name and not file_id):
                if os.path.exists(os.path.join(samples_dir, 'sales_data.csv')):
                    file_path = os.path.join(samples_dir, 'sales_data.csv')
                    active_dataset['file_path'] = file_path
                    active_dataset['original_name'] = orig_name or 'sales_data.csv'
                    active_dataset['is_sample'] = True
                    session['active_csv'] = active_dataset
            else:
                print(f"[WARN] Custom uploaded dataset {orig_name} not yet restored on disk")
                return None, active_dataset

    # Check if file on disk is large and should be streamed via CSVStreamingEngine
    try:
        if active_dataset.get('is_streaming_large') or os.path.getsize(file_path) > STREAMING_THRESHOLD_BYTES:
            bundle = CSVStreamingEngine.analyze_csv_file(file_path)
            bundle['full_file_path'] = file_path
            if file_id:
                _STREAM_BUNDLES_CACHE[file_id] = bundle
            return bundle['sample_df'], active_dataset
    except Exception as e:
        print(f"[WARN] Streaming check failed, trying standard load: {e}")

    try:
        df, _, _ = CSVDetector.load_dataframe(file_path)
        return df, active_dataset
    except Exception as e:
        print(f"[WARN] Failed loading dataframe from {file_path}: {e}")
        return None, active_dataset

def ensure_active_dataframe(payload=None):
    """
    Returns (df, active_dataset). If df is not currently available on disk
    (e.g. cold serverless instance), automatically restores from payload['stream_bundle']
    or payload['csv_content'].
    """
    df, active_dataset = get_active_dataframe()
    if df is not None:
        return df, active_dataset

    if payload and isinstance(payload, dict):
        if payload.get('stream_bundle'):
            try:
                bundle_info = payload['stream_bundle']
                file_id = (active_dataset.get('file_id') if active_dataset else None) or bundle_info.get('file_id') or uuid.uuid4().hex[:12]
                orig_name = bundle_info.get('original_name') or (active_dataset.get('original_name') if active_dataset else 'dataset.csv')
                sample_csv = bundle_info.get('sample_csv', '')
                _ingest_bundle_into_cache(file_id, orig_name, bundle_info, sample_csv)
                return _STREAM_BUNDLES_CACHE[file_id]['sample_df'], session.get('active_csv')
            except Exception as e:
                print(f"[WARN] Failed restoring stream_bundle from payload: {e}")

        if payload.get('csv_content'):
            csv_text = str(payload.get('csv_content', '')).strip()
            orig_name = payload.get('original_name') or (active_dataset.get('original_name') if active_dataset else 'dataset.csv')
            if csv_text:
                try:
                    file_id = (active_dataset.get('file_id') if active_dataset else None) or uuid.uuid4().hex[:12]
                    clean_name = secure_filename(orig_name) or 'dataset.csv'
                    stored_filename = f"{file_id}_{clean_name}"
                    uploads_dir = get_uploads_folder()
                    file_path = os.path.join(uploads_dir, stored_filename)
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(csv_text)
                    profile, err, _ = _finalize_uploaded_file(file_path, file_id, clean_name)
                    if not err:
                        return get_active_dataframe()
                except Exception as e:
                    print(f"[WARN] Failed self-healing dataset from payload: {e}")

    return None, active_dataset


def _ingest_bundle_into_cache(file_id, original_name, bundle_data, sample_csv=''):
    """Stores a browser-computed streaming analytics bundle into server caches & session."""
    clean_name = secure_filename(original_name) or 'dataset.csv'
    stored_filename = f"{file_id}_{clean_name}"
    uploads_dir = get_uploads_folder()
    file_path = os.path.join(uploads_dir, stored_filename)

    if sample_csv and sample_csv.strip():
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(sample_csv)
        sample_df, _, _ = CSVDetector.load_dataframe(file_path)
    else:
        cols = [c['name'] for c in bundle_data.get('profile', {}).get('columns', [])]
        sample_df = pd.DataFrame(columns=cols)

    profile = bundle_data.get('profile', {})
    profile['is_streaming_large'] = True
    if 'column_counts' not in profile:
        profile['column_counts'] = {
            'numerical': len(profile.get('numerical_columns', [])),
            'categorical': len(profile.get('categorical_columns', [])),
            'datetime': len(profile.get('datetime_columns', [])),
            'identifier': len(profile.get('identifier_columns', [])),
            'total': profile.get('total_columns', len(profile.get('columns', [])))
        }
    if 'file_size' not in profile:
        sz_b = int(profile.get('file_size_bytes', 0) or 0)
        profile['file_size'] = f"{sz_b / (1024 * 1024):.2f} MB" if sz_b >= 1024 * 1024 else f"{sz_b / 1024:.1f} KB"
    if 'memory_usage' not in profile:
        profile['memory_usage'] = 'Streamed'
    if 'duplicate_rows' not in profile:
        profile['duplicate_rows'] = 0
    _STREAM_BUNDLES_CACHE[file_id] = {
        'profile': profile,
        'stats_summary': bundle_data.get('stats_summary', []),
        'cat_summary': bundle_data.get('cat_summary', []),
        'correlations': bundle_data.get('correlations', {'columns': [], 'matrix': [], 'top_correlations': []}),
        'kpis': bundle_data.get('kpis', []),
        'insights': bundle_data.get('insights', []),
        'sample_df': sample_df,
        'full_file_path': None
    }
    _UPLOADED_CSV_CACHE[file_id] = {
        'filename': clean_name,
        'content': sample_csv,
        'file_path': file_path
    }
    session['active_csv'] = {
        'file_id': file_id,
        'stored_filename': stored_filename,
        'original_name': clean_name,
        'file_path': file_path,
        'domain': profile.get('domain', {}).get('domain', 'General Tabular Dataset'),
        'is_sample': False,
        'is_streaming_large': True,
        'csv_b64_zlib': None,
        'rows': profile.get('total_rows', 0),
        'columns': profile.get('total_columns', 0),
        'health_score': profile.get('health_score', 100.0)
    }
    return profile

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
    is_serverless = bool(os.getenv('VERCEL'))
    return render_template(
        'csv/upload.html',
        active_dataset=active_dataset,
        samples=ALLOWED_SAMPLES,
        is_serverless=is_serverless
    )

@csv_bp.route('/upload', methods=['POST'])
def upload_file():
    """
    Accepts CSV uploads, validates file type, streams to uploads/,
    profiles schema (via CSVStreamingEngine for large datasets), and returns metadata.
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

    profile, err, status_code = _finalize_uploaded_file(file_path, file_id, original_name)
    if err:
        return jsonify({'success': False, 'error': err}), status_code

    return jsonify({
        'success': True,
        'file_id': file_id,
        'original_name': original_name,
        'profile': profile
    })


@csv_bp.route('/api/upload-chunk', methods=['POST'])
def api_upload_chunk():
    """Receives a binary slice (<=2MB) of a large CSV upload."""
    upload_id = secure_filename(str(request.form.get('upload_id', '')))
    chunk_file = request.files.get('chunk')
    try:
        chunk_index = int(request.form.get('chunk_index', -1))
    except (TypeError, ValueError):
        chunk_index = -1

    if not upload_id or chunk_index < 0 or chunk_file is None:
        return jsonify({'success': False, 'error': 'Invalid chunk upload parameters'}), 400

    uploads_dir = get_uploads_folder()
    chunk_dir = os.path.join(uploads_dir, f"chunks_{upload_id}")

    if chunk_index > 0 and not os.path.isdir(chunk_dir):
        return jsonify({
            'success': False,
            'code': 'container_miss',
            'error': 'Server container state reset during chunked upload'
        }), 409

    os.makedirs(chunk_dir, exist_ok=True)
    part_path = os.path.join(chunk_dir, f"part_{chunk_index:06d}")
    try:
        chunk_file.save(part_path)
    except Exception as e:
        return jsonify({'success': False, 'error': f'Failed saving chunk: {str(e)}'}), 500

    return jsonify({'success': True, 'chunk_index': chunk_index})


@csv_bp.route('/api/upload-complete', methods=['POST'])
def api_upload_complete():
    """Assembles uploaded CSV chunks on disk and runs CSVStreamingEngine."""
    data = request.get_json(silent=True) or {}
    upload_id = secure_filename(str(data.get('upload_id', '')))
    original_name = secure_filename(str(data.get('filename', 'dataset.csv'))) or 'dataset.csv'
    try:
        total_chunks = int(data.get('total_chunks', 0))
    except (TypeError, ValueError):
        total_chunks = 0

    if not upload_id or total_chunks <= 0:
        return jsonify({'success': False, 'error': 'Invalid upload completion metadata'}), 400

    uploads_dir = get_uploads_folder()
    chunk_dir = os.path.join(uploads_dir, f"chunks_{upload_id}")
    if not os.path.isdir(chunk_dir):
        return jsonify({
            'success': False,
            'code': 'container_miss',
            'error': 'Upload chunks missing on server'
        }), 409

    file_id = uuid.uuid4().hex[:12]
    stored_filename = f"{file_id}_{original_name}"
    file_path = os.path.join(uploads_dir, stored_filename)

    try:
        with open(file_path, 'wb') as out_f:
            for idx in range(total_chunks):
                part_path = os.path.join(chunk_dir, f"part_{idx:06d}")
                if not os.path.exists(part_path):
                    raise FileNotFoundError(f"Missing chunk {idx}")
                with open(part_path, 'rb') as in_f:
                    shutil.copyfileobj(in_f, out_f, length=1024 * 1024)
    except FileNotFoundError:
        shutil.rmtree(chunk_dir, ignore_errors=True)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
        return jsonify({
            'success': False,
            'code': 'container_miss',
            'error': 'Missing chunk on server container'
        }), 409
    except Exception as e:
        shutil.rmtree(chunk_dir, ignore_errors=True)
        return jsonify({'success': False, 'error': f'Failed assembling file: {str(e)}'}), 500

    shutil.rmtree(chunk_dir, ignore_errors=True)

    profile, err, status_code = _finalize_uploaded_file(file_path, file_id, original_name)
    if err:
        return jsonify({'success': False, 'error': err}), status_code

    return jsonify({
        'success': True,
        'file_id': file_id,
        'original_name': original_name,
        'profile': profile
    })


@csv_bp.route('/api/ingest-stream-summary', methods=['POST'])
def api_ingest_stream_summary():
    """
    Accepts pre-computed streaming summary + stratified sample CSV from the browser
    for huge CSVs on serverless hosts (where raw upload > 4.5 MB exceeds edge limit).
    """
    data = request.get_json(silent=True) or {}
    profile = data.get('profile')
    if not profile or not isinstance(profile, dict):
        return jsonify({'success': False, 'error': 'Missing dataset profile payload'}), 400

    file_id = secure_filename(str(data.get('file_id', ''))) or uuid.uuid4().hex[:12]
    original_name = secure_filename(str(data.get('original_name', 'dataset.csv'))) or 'dataset.csv'
    sample_csv = data.get('sample_csv', '')

    try:
        stored_profile = _ingest_bundle_into_cache(file_id, original_name, data, sample_csv)
        log_analysis_history(stored_profile)
        return jsonify({
            'success': True,
            'file_id': file_id,
            'original_name': original_name,
            'profile': stored_profile
        })
    except Exception as e:
        return jsonify({'success': False, 'error': f'Failed ingesting stream summary: {str(e)}'}), 422

@csv_bp.route('/api/restore-csv', methods=['POST'])
def api_restore_csv():
    """
    Restores an active uploaded CSV (or streaming summary bundle) from browser
    sessionStorage if the serverless container restarted or /tmp was reset.
    """
    data = request.get_json(silent=True) or {}
    if data.get('stream_bundle'):
        bundle = data['stream_bundle']
        original_name = bundle.get('original_name', 'dataset.csv')
        file_id = bundle.get('file_id') or uuid.uuid4().hex[:12]
        try:
            profile = _ingest_bundle_into_cache(file_id, original_name, bundle, bundle.get('sample_csv', ''))
            return jsonify({
                'success': True,
                'file_id': file_id,
                'original_name': profile.get('file_name', original_name),
                'profile': profile
            })
        except Exception as e:
            return jsonify({'success': False, 'error': f'Stream restore failed: {str(e)}'}), 422

    csv_text = data.get('csv_content', '')
    original_name = data.get('original_name', 'dataset.csv')
    file_id = data.get('file_id') or uuid.uuid4().hex[:12]

    if not csv_text or not csv_text.strip():
        return jsonify({'success': False, 'error': 'No CSV content provided'}), 400

    clean_name = secure_filename(original_name) or 'dataset.csv'
    stored_filename = f"{file_id}_{clean_name}"
    uploads_dir = get_uploads_folder()
    file_path = os.path.join(uploads_dir, stored_filename)

    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(csv_text)
    except Exception as e:
        return jsonify({'success': False, 'error': f'Could not write restored file: {str(e)}'}), 500

    profile, err, status_code = _finalize_uploaded_file(file_path, file_id, clean_name)
    if err:
        return jsonify({'success': False, 'error': err}), status_code

    return jsonify({
        'success': True,
        'file_id': file_id,
        'original_name': clean_name,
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
        'domain': profile['domain']['domain'],
        'is_sample': True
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
    df, active_dataset = ensure_active_dataframe()
    if df is None or not active_dataset:
        return jsonify({'success': False, 'error': 'No active dataset in session'}), 404

    try:
        bundle = _get_active_stream_bundle()
        if bundle and bundle.get('profile'):
            return jsonify({'success': True, 'profile': bundle['profile'], 'dataset_info': active_dataset})

        file_path = active_dataset.get('file_path', '')
        if file_path and os.path.exists(file_path):
            profile = CSVDetector.profile_dataset(file_path)
        else:
            num_cols = []
            for c in df.columns:
                try:
                    s = CSVAnalyzer.get_numerical_statistics(df, c)
                    if s and s.get('count', 0) > 0:
                        num_cols.append(c)
                except Exception:
                    continue
            cat_cols = [c for c in df.columns if c not in num_cols]
            profile = {
                'domain': {'domain': active_dataset.get('domain', 'General Dataset'), 'icon': 'fa-solid fa-table'},
                'total_rows': len(df),
                'total_columns': len(df.columns),
                'health_score': 100.0,
                'numerical_columns': num_cols,
                'categorical_columns': cat_cols,
                'datetime_columns': []
            }
        return jsonify({'success': True, 'profile': profile, 'dataset_info': active_dataset})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@csv_bp.route('/clear-session', methods=['POST'])
def clear_session_dataset():
    """Clears the currently active CSV dataset from session."""
    active_dataset = session.pop('active_csv', None)
    if active_dataset:
        fid = active_dataset.get('file_id')
        if fid:
            _UPLOADED_CSV_CACHE.pop(fid, None)
            _STREAM_BUNDLES_CACHE.pop(fid, None)
        if os.path.exists(active_dataset.get('file_path', '')):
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
        # Check if active_dataset was set by upload and is waiting for client-side restoration
        active_dataset = session.get('active_csv')
        if active_dataset and active_dataset.get('original_name'):
            dummy_profile = {
                'domain': {'domain': active_dataset.get('domain', 'General Dataset'), 'icon': 'fa-solid fa-table'},
                'total_rows': 0,
                'total_columns': 0,
                'health_score': 100.0,
                'numerical_columns': [],
                'categorical_columns': [],
                'datetime_columns': []
            }
            return render_template(
                'csv/analyze.html',
                dataset=active_dataset,
                profile=dummy_profile,
                stats_summary=[],
                cat_summary=[],
                initial_correlations=None,
                needs_restore=True
            )
        flash('Please upload or select a CSV dataset first.', 'warning')
        return redirect(url_for('csv.upload_page'))

    bundle = _get_active_stream_bundle()
    if bundle:
        profile = bundle['profile']
        stats_summary = bundle.get('stats_summary', [])
        cat_summary = bundle.get('cat_summary', [])
        initial_correlations = bundle.get('correlations')
    else:
        try:
            profile = CSVDetector.profile_dataset(active_dataset['file_path'], preview_limit=5)
        except Exception:
            profile = {
                'domain': {'domain': active_dataset.get('domain', 'General Dataset'), 'icon': 'fa-solid fa-table'},
                'total_rows': len(df),
                'total_columns': len(df.columns),
                'health_score': 100.0,
                'numerical_columns': [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])],
                'categorical_columns': [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])],
                'datetime_columns': []
            }

        # Pre-calculate complete descriptive statistics summary table
        stats_summary = []
        for c in df.columns:
            try:
                st = CSVAnalyzer.get_numerical_statistics(df, c)
                if st and st.get('count', 0) > 0:
                    stats_summary.append(st)
            except Exception:
                continue

        # Pre-calculate categorical summaries
        cat_summary = []
        cat_cols = profile.get('categorical_columns', [])[:8]
        for c in cat_cols:
            try:
                cs = CSVAnalyzer.get_categorical_summary(df, c, top_n=5)
                if cs:
                    total_cnt = cs.get('total_count', len(df))
                    mf_cnt = cs.get('most_frequent_count', 0)
                    cs['mode'] = cs.get('most_frequent', 'N/A')
                    cs['mode_count'] = mf_cnt
                    cs['mode_percentage'] = round((mf_cnt / total_cnt * 100), 1) if total_cnt > 0 else 0
                    for cat_item in cs.get('top_categories', []):
                        cat_item['value'] = cat_item.get('category', '')
                    cat_summary.append(cs)
            except Exception:
                continue

        try:
            initial_correlations = CSVAnalyzer.calculate_correlation_matrix(df)
        except Exception:
            initial_correlations = None

    # Pre-calculate initial chart for immediate rendering without client delay
    initial_chart = None
    try:
        brand_colors = [
            'rgba(79, 70, 229, 0.85)', 'rgba(14, 165, 233, 0.85)',
            'rgba(16, 185, 129, 0.85)', 'rgba(245, 158, 11, 0.85)',
            'rgba(139, 92, 246, 0.85)', 'rgba(239, 68, 68, 0.85)'
        ]
        cat_choices = profile.get('categorical_columns', []) + profile.get('datetime_columns', [])
        group_col = cat_choices[0] if cat_choices else df.columns[0]

        num_choices = profile.get('numerical_columns', [])
        if num_choices:
            metric_col = num_choices[0]
            agg_func = 'sum'
        else:
            metric_col = df.columns[1] if len(df.columns) > 1 else df.columns[0]
            agg_func = 'count'

        if bundle and bundle.get('full_file_path') and os.path.exists(bundle['full_file_path']):
            agg = CSVStreamingEngine.streaming_group_aggregation(
                bundle['full_file_path'], group_col, metric_col, agg_func
            )
        else:
            agg = CSVAnalyzer.calculate_group_aggregation(df, group_col, metric_col, agg_func)
        top_results = agg['results'][:12]
        labels = [item['category'] for item in top_results]
        values = [item['value'] for item in top_results]

        initial_chart = {
            'type': 'bar',
            'data': {
                'labels': labels,
                'datasets': [{
                    'label': f'{agg_func.upper()} of {metric_col}',
                    'data': values,
                    'backgroundColor': brand_colors[0],
                    'borderColor': brand_colors[0].replace('0.85', '1.0'),
                    'borderWidth': 1
                }]
            },
            'options': {
                'scales': {
                    'x': {'title': {'display': True, 'text': group_col}},
                    'y': {'title': {'display': True, 'text': f'{agg_func.upper()} of {metric_col}'}}
                }
            }
        }
    except Exception as e:
        print(f"[WARN] Failed generating initial_chart: {e}")

    return render_template(
        'csv/analyze.html',
        dataset=active_dataset,
        profile=profile,
        stats_summary=stats_summary,
        cat_summary=cat_summary,
        initial_chart=initial_chart,
        initial_correlations=initial_correlations,
        needs_restore=False
    )

@csv_bp.route('/explorer')
def explorer_page():
    """Renders the full tabular Data Explorer & Date Range Comparison interface."""
    df, active_dataset = get_active_dataframe()
    if df is None:
        flash('Please upload or select a CSV dataset first.', 'warning')
        return redirect(url_for('csv.upload_page'))

    bundle = _get_active_stream_bundle()
    profile = bundle['profile'] if (bundle and bundle.get('profile')) else CSVDetector.profile_dataset(active_dataset['file_path'], preview_limit=5)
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
    """Returns domain-specific KPIs for active dataset with robust fallback."""
    df, active_dataset = ensure_active_dataframe()
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    bundle = _get_active_stream_bundle()
    if bundle and bundle.get('kpis'):
        return jsonify({'success': True, 'kpis': bundle['kpis']})

    try:
        domain_name = active_dataset.get('domain', 'General')
        kpis = CSVAnalyzer.compute_domain_kpis(df, domain_name)
        if not kpis:
            num_count = sum(1 for c in df.columns if pd.api.types.is_numeric_dtype(df[c]))
            kpis = [
                {'label': 'Total Records', 'value': f"{len(df):,}", 'subtext': 'Rows in dataset', 'icon': 'fa-solid fa-list-ol'},
                {'label': 'Attributes', 'value': f"{len(df.columns)}", 'subtext': 'Columns parsed', 'icon': 'fa-solid fa-columns'},
                {'label': 'Numeric Attributes', 'value': f"{num_count}", 'subtext': 'Metrics available for stats', 'icon': 'fa-solid fa-hashtag'}
            ]
        return jsonify({'success': True, 'kpis': kpis})
    except Exception as e:
        print(f"[ERROR] compute_domain_kpis failed: {e}")
        num_count = sum(1 for c in df.columns if pd.api.types.is_numeric_dtype(df[c]))
        kpis = [
            {'label': 'Total Records', 'value': f"{len(df):,}", 'subtext': 'Rows in dataset', 'icon': 'fa-solid fa-list-ol'},
            {'label': 'Attributes', 'value': f"{len(df.columns)}", 'subtext': 'Columns parsed', 'icon': 'fa-solid fa-columns'},
            {'label': 'Numeric Attributes', 'value': f"{num_count}", 'subtext': 'Metrics available for stats', 'icon': 'fa-solid fa-hashtag'}
        ]
        return jsonify({'success': True, 'kpis': kpis})

@csv_bp.route('/api/insights')
def api_insights():
    """Returns automated business insights and anomalies for active dataset with robust fallback."""
    df, active_dataset = ensure_active_dataframe()
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    bundle = _get_active_stream_bundle()
    if bundle and bundle.get('insights'):
        return jsonify({'success': True, 'insights': bundle['insights']})

    try:
        file_path = active_dataset.get('file_path', '')
        if file_path and os.path.exists(file_path):
            profile = CSVDetector.profile_dataset(file_path, preview_limit=1)
        else:
            profile = {
                'domain': {'domain': active_dataset.get('domain', 'General'), 'icon': 'fa-solid fa-table'},
                'health_score': 100.0
            }
        insights = CSVInsights.generate_insights(df, profile['domain'], profile)
        return jsonify({'success': True, 'insights': insights})
    except Exception as e:
        print(f"[ERROR] generate_insights failed: {e}")
        insights = [
            {
                'type': 'Data Health & Scope',
                'badge': 'success',
                'icon': 'fa-solid fa-shield-halved',
                'title': f"Dataset Overview: {len(df):,} records across {len(df.columns)} attributes",
                'text': f"Dataset parsed with <strong>{len(df):,}</strong> records and <strong>{len(df.columns)}</strong> attributes."
            }
        ]
        return jsonify({'success': True, 'insights': insights})

@csv_bp.route('/api/stats', methods=['POST'])
def api_stats():
    """Computes descriptive statistics and IQR outliers for requested column."""
    data = request.get_json(silent=True) or {}
    df, _ = ensure_active_dataframe(data)
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    column = data.get('column')
    bundle = _get_active_stream_bundle()

    if column:
        if bundle and bundle.get('stats_summary'):
            for st in bundle['stats_summary']:
                if st.get('column') == column:
                    return jsonify({'success': True, 'stats': st})
        try:
            stats = CSVAnalyzer.get_numerical_statistics(df, column)
            return jsonify({'success': True, 'stats': stats})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 400
    else:
        if bundle and bundle.get('stats_summary') is not None:
            return jsonify({'success': True, 'stats_list': bundle['stats_summary']})
        all_stats = []
        for c in df.columns:
            try:
                s = CSVAnalyzer.get_numerical_statistics(df, c)
                if s and s.get('count', 0) > 0:
                    all_stats.append(s)
            except Exception:
                continue
        return jsonify({'success': True, 'stats_list': all_stats})

@csv_bp.route('/api/groupby', methods=['POST'])
def api_groupby():
    """Computes group-by aggregations for categorical vs numerical attribute."""
    data = request.get_json(silent=True) or {}
    df, _ = ensure_active_dataframe(data)
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    group_col = data.get('group_by')
    val_col = data.get('value')
    agg_func = data.get('agg_func', 'sum')

    if not group_col or not val_col:
        return jsonify({'success': False, 'error': 'Missing group_by or value column'}), 400

    try:
        bundle = _get_active_stream_bundle()
        if bundle and bundle.get('full_file_path') and os.path.exists(bundle['full_file_path']):
            results = CSVStreamingEngine.streaming_group_aggregation(
                bundle['full_file_path'], group_col, val_col, agg_func
            )
        else:
            results = CSVAnalyzer.calculate_group_aggregation(df, group_col, val_col, agg_func)
        return jsonify({'success': True, 'data': results})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@csv_bp.route('/api/correlations', methods=['GET', 'POST'])
def api_correlations():
    """Computes Pearson correlation matrix cleanly from streamed bundle or active DataFrame."""
    data = request.get_json(silent=True) or {} if request.method == 'POST' else None
    df, _ = ensure_active_dataframe(data)
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404

    try:
        bundle = _get_active_stream_bundle()
        if bundle and bundle.get('correlations'):
            return jsonify({'success': True, 'data': bundle['correlations']})
        corr_data = CSVAnalyzer.calculate_correlation_matrix(df)
        return jsonify({'success': True, 'data': corr_data})
    except Exception as e:
        return jsonify({'success': False, 'error': f'Correlation calculation failed: {str(e)}'}), 422

@csv_bp.route('/api/chart-data', methods=['POST'])
def api_chart_data():
    """
    Returns ready-to-render Chart.js datasets for Bar, Line, Doughnut, and Scatter charts.
    """
    data = request.get_json(silent=True) or {}
    df, _ = ensure_active_dataframe(data)
    if df is None:
        return jsonify({'success': False, 'error': 'No active dataset'}), 404
    bundle = _get_active_stream_bundle()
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

    def _compute_agg(g_col, m_col, a_fn):
        if bundle and bundle.get('full_file_path') and os.path.exists(bundle['full_file_path']):
            return CSVStreamingEngine.streaming_group_aggregation(
                bundle['full_file_path'], g_col, m_col, a_fn
            )
        return CSVAnalyzer.calculate_group_aggregation(df, g_col, m_col, a_fn)

    if chart_type == 'scatter':
        if not metric_col or not secondary_col:
            return jsonify({'success': False, 'error': 'Scatter plots require two numerical metrics'}), 400
        if metric_col not in df.columns or secondary_col not in df.columns:
            return jsonify({'success': False, 'error': 'Selected scatter columns not found'}), 400

        x_ser = CSVAnalyzer._clean_numeric_series(df[metric_col])
        y_ser = CSVAnalyzer._clean_numeric_series(df[secondary_col])
        valid = x_ser.notna() & y_ser.notna() & np.isfinite(x_ser) & np.isfinite(y_ser)
        x_vals = x_ser[valid].to_numpy(dtype=float)[:2000]
        y_vals = y_ser[valid].to_numpy(dtype=float)[:2000]
        scatter_points = [{'x': round(float(xv), 2), 'y': round(float(yv), 2)} for xv, yv in zip(x_vals, y_vals)]

        chart_config = {
            'type': 'scatter',
            'data': {
                'datasets': [{
                    'label': f'{metric_col} vs {secondary_col}',
                    'data': scatter_points,
                    'backgroundColor': brand_colors[0],
                    'borderColor': border_colors[0],
                    'pointRadius': 4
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

        agg = _compute_agg(group_col, metric_col, agg_func)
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

    agg = _compute_agg(group_col, metric_col, agg_func)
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

    bundle = _get_active_stream_bundle()
    profile = bundle['profile'] if (bundle and bundle.get('profile')) else CSVDetector.profile_dataset(active_dataset['file_path'])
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

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Attribute', 'Count', 'Mean', 'Median', 'Mode', 'Std_Dev', 'Variance', 'Min', 'Max', 'IQR', 'Outlier_Count', 'Outlier_Percentage', 'Skewness', 'Distribution'])

    bundle = _get_active_stream_bundle()
    if bundle and bundle.get('stats_summary'):
        stats_iterable = bundle['stats_summary']
    else:
        stats_iterable = []
        for c in df.columns:
            try:
                st = CSVAnalyzer.get_numerical_statistics(df, c)
                if st and st.get('count', 0) > 0:
                    stats_iterable.append(st)
            except Exception:
                continue

    for st in stats_iterable:
        writer.writerow([
            st['column'], st['count'], st['mean'], st['median'], st['mode'],
            st['std_dev'], st['variance'], st['min'], st['max'], st['iqr'],
            st['outlier_count'], f"{st['outlier_percentage']}%", st['skewness'], st['skew_description']
        ])

    output.seek(0)
    bytes_io = io.BytesIO(output.getvalue().encode('utf-8'))
    filename_clean = secure_filename(active_dataset.get('original_name', 'dataset').replace('.csv', ''))

    return send_file(
        bytes_io,
        mimetype='text/csv',
        as_attachment=True,
        download_name=f"ShopScope_{filename_clean}_Summary.csv"
    )
