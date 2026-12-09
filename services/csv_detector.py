"""
ShopScope CSV Detection & Profiling Engine
Performs intelligent CSV ingestion, encoding & delimiter sniffing,
column classification, schema profiling, data health auditing,
dataset domain heuristic detection, and preview extraction.
"""
import os
import io
import re
import csv
import pandas as pd
import numpy as np
from datetime import datetime

class CSVDetector:
    """
    Intelligent CSV schema detector and data profiler using Pandas and NumPy.
    """

    SUPPORTED_ENCODINGS = ['utf-8-sig', 'utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
    POSSIBLE_DELIMITERS = [',', ';', '\t', '|']

    DOMAIN_KEYWORDS = {
        'Sales & E-Commerce': {
            'keywords': ['sale', 'revenue', 'price', 'product', 'order', 'customer', 'units', 'profit', 'margin', 'discount', 'sku', 'cart'],
            'icon': 'fa-solid fa-cart-shopping',
            'recommended_analyses': ['Sales Performance by Category', 'Revenue Trends Over Time', 'Regional Performance', 'Profit Margin Analysis']
        },
        'Student & Academic Performance': {
            'keywords': ['student', 'grade', 'score', 'exam', 'math', 'science', 'attendance', 'marks', 'academic', 'subject', 'class', 'gpa'],
            'icon': 'fa-solid fa-graduation-cap',
            'recommended_analyses': ['Subject Score Distribution', 'Attendance vs Performance Correlation', 'Grade Breakdown', 'Top Performers Ranking']
        },
        'Employee HR & Attrition': {
            'keywords': ['employee', 'salary', 'department', 'attrition', 'job', 'role', 'performance_rating', 'overtime', 'satisfaction', 'tenure', 'years'],
            'icon': 'fa-solid fa-users',
            'recommended_analyses': ['Attrition Rate by Department', 'Salary Distribution Analysis', 'Satisfaction vs Rating Correlation', 'Tenure Progression']
        },
        'Financial Transactions': {
            'keywords': ['transaction', 'amount', 'balance', 'account', 'credit', 'debit', 'bank', 'transfer', 'invoice', 'payment'],
            'icon': 'fa-solid fa-landmark',
            'recommended_analyses': ['Cash Flow Over Time', 'Credit vs Debit Distribution', 'Transaction Category Breakdown', 'Balance Volatility']
        },
        'Attendance & Shift Records': {
            'keywords': ['attendance', 'check_in', 'check_out', 'hours', 'shift', 'present', 'absent', 'late', 'leave', 'punch'],
            'icon': 'fa-solid fa-calendar-check',
            'recommended_analyses': ['Attendance Rate by Department', 'Late Arrival Patterns', 'Total Working Hours Distribution', 'Leave Frequency']
        }
    }

    @classmethod
    def detect_encoding_and_delimiter(cls, file_path):
        """
        Detects the best matching encoding and delimiter for a CSV file.
        Gracefully handles empty files, BOM prefixes, and diverse delimiters.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        file_size = os.path.getsize(file_path)
        if file_size == 0:
            raise ValueError("The uploaded CSV file is empty (0 bytes). Please upload a CSV file with data.")

        best_encoding = 'utf-8-sig'
        best_delimiter = ','
        
        # 1. Detect encoding
        raw_bytes = None
        for enc in cls.SUPPORTED_ENCODINGS:
            try:
                with open(file_path, 'r', encoding=enc) as f:
                    sample = f.read(8192)
                    if sample and sample.strip():
                        best_encoding = enc
                        raw_bytes = sample
                        break
            except (UnicodeDecodeError, LookupError):
                continue
                
        if raw_bytes is None:
            best_encoding = 'latin-1'
            with open(file_path, 'r', encoding=best_encoding, errors='replace') as f:
                raw_bytes = f.read(8192)

        if not raw_bytes or not raw_bytes.strip():
            raise ValueError("The CSV file contains no readable content. Please upload a populated dataset.")

        # 2. Sniff delimiter with sniffer and resilient line-by-line fallback
        try:
            sniffer = csv.Sniffer()
            dialect = sniffer.sniff(raw_bytes, delimiters=',;\t|')
            best_delimiter = dialect.delimiter
        except Exception:
            # Smart line-by-line delimiter sniffing fallback
            lines = [l for l in raw_bytes.splitlines() if l.strip()][:15]
            if lines:
                scores = {}
                for d in cls.POSSIBLE_DELIMITERS:
                    line_counts = [l.count(d) for l in lines]
                    # Give bonus if delimiter appears equally across all sampled lines
                    if min(line_counts) > 0 and (max(line_counts) == min(line_counts)):
                        scores[d] = line_counts[0] * 100
                    else:
                        scores[d] = sum(line_counts)
                best_delimiter = max(scores, key=scores.get) if scores and max(scores.values()) > 0 else ','
            else:
                best_delimiter = ','

        return best_encoding, best_delimiter

    @classmethod
    def load_dataframe(cls, file_path):
        """
        Loads CSV into a Pandas DataFrame safely with encoding fallback,
        header sanitization, and intelligent numeric column coercion (currency, commas, percentages).
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        encoding, delimiter = cls.detect_encoding_and_delimiter(file_path)

        df = None
        # Attempt primary and fallback engines
        for enc in [encoding, 'utf-8-sig', 'utf-8', 'latin-1', 'cp1252']:
            for sep in [delimiter, ',', ';', '\t', None]:
                try:
                    df = pd.read_csv(
                        file_path,
                        encoding=enc,
                        sep=sep,
                        engine='python' if sep is None else 'c',
                        on_bad_lines='skip',
                        low_memory=False
                    )
                    if df is not None and not df.empty:
                        encoding = enc
                        delimiter = sep or ','
                        break
                except Exception:
                    continue
            if df is not None and not df.empty:
                break

        if df is None:
            try:
                df = pd.read_csv(
                    file_path,
                    encoding='latin-1',
                    sep=None,
                    engine='python',
                    on_bad_lines='skip'
                )
            except Exception as e:
                raise ValueError(f"Could not parse CSV file: {e}")

        # Clean & deduplicate column names (strip BOM, quotes, whitespace; ensure uniqueness)
        seen_cols = {}
        clean_cols = []
        for i, col in enumerate(df.columns):
            c_str = str(col).replace('\ufeff', '').strip().strip('"').strip("'")
            if not c_str or c_str.lower().startswith('unnamed:'):
                c_str = f"Column_{i+1}"
            if c_str in seen_cols:
                seen_cols[c_str] += 1
                c_str = f"{c_str}_{seen_cols[c_str]}"
            else:
                seen_cols[c_str] = 1
            clean_cols.append(c_str)
        df.columns = clean_cols

        # Drop rows that are completely NaN or whitespace
        df = df.dropna(how='all')
        if len(df) == 0:
            raise ValueError("The uploaded dataset contains headers but has no data rows.")

        # Intelligent Numeric Coercion (sample-first to stay O(1) on non-numeric text columns):
        # Detect numbers formatted with currency signs ($ ₹ € £ ¥ Rs. INR), commas (1,250), percentages (15%), or accounting parens
        for col in df.columns:
            series = df[col]
            if pd.api.types.is_numeric_dtype(series):
                continue

            non_null = series.dropna()
            if len(non_null) == 0:
                continue

            sample_vals = non_null.head(2000).astype(str).str.strip()
            cleaned = sample_vals.str.replace(r'[$€£¥₹]', '', regex=True)
            cleaned = cleaned.str.replace(r'^(?:Rs\.?|INR|USD|EUR|GBP)\s*', '', regex=True, case=False)
            cleaned = cleaned.str.replace(r'[,\s%]', '', regex=True)
            cleaned = cleaned.str.replace(r'^\((.*)\)$', r'-\1', regex=True)

            coerced = pd.to_numeric(cleaned, errors='coerce')
            valid_ratio = coerced.notnull().sum() / len(sample_vals)

            # If >= 70% of non-null sampled values parse cleanly as numbers, coerce the entire column
            if valid_ratio >= 0.70:
                full_str = df[col].astype(str).str.strip()
                full_cleaned = full_str.str.replace(r'[$€£¥₹]', '', regex=True)
                full_cleaned = full_cleaned.str.replace(r'^(?:Rs\.?|INR|USD|EUR|GBP)\s*', '', regex=True, case=False)
                full_cleaned = full_cleaned.str.replace(r'[,\s%]', '', regex=True)
                full_cleaned = full_cleaned.str.replace(r'^\((.*)\)$', r'-\1', regex=True)
                df[col] = pd.to_numeric(full_cleaned, errors='coerce')

        return df, encoding, delimiter

    @classmethod
    def classify_column(cls, df, col_name):
        """
        Determines semantic column type: 'identifier', 'datetime', 'numerical', 'categorical', or 'text'.
        """
        series = df[col_name]
        if isinstance(series, pd.DataFrame):
            series = series.iloc[:, 0]
        col_lower = str(col_name).lower()
        non_null = series.dropna()
        total_valid = len(non_null)
        
        if total_valid == 0:
            return 'empty'

        # Use representative sample for large columns to keep classification sub-millisecond
        eval_series = non_null.head(5000) if total_valid > 5000 else non_null
        eval_len = len(eval_series)

        # 1. Identifier check: name contains id/code/uuid and high uniqueness
        is_id_name = any(re.search(rf'\b{term}\b', col_lower) or col_lower.endswith(f'_{term}') or col_lower.endswith(term) for term in ['id', 'uuid', 'code', 'record', 'key', 'no', 'num'])
        unique_count = eval_series.nunique()
        unique_ratio = unique_count / eval_len if eval_len > 0 else 0

        if is_id_name and unique_ratio > 0.8:
            return 'identifier'

        # 2. Datetime check
        if pd.api.types.is_datetime64_any_dtype(series):
            return 'datetime'
            
        if series.dtype == 'object' or isinstance(series.dtype, pd.StringDtype):
            # Sample first 20 non-null values
            sample_vals = eval_series.head(20).astype(str).tolist()
            if sample_vals:
                valid_date_matches = 0
                for v in sample_vals:
                    v_str = v.strip()
                    if v_str.isdigit() and len(v_str) < 6:
                        continue
                    try:
                        parsed = pd.to_datetime(v_str, errors='coerce')
                        if pd.notnull(parsed):
                            valid_date_matches += 1
                    except Exception:
                        pass
                if (valid_date_matches / len(sample_vals)) >= 0.75:
                    return 'datetime'

        # 3. Numerical check
        if pd.api.types.is_numeric_dtype(series):
            if is_id_name and unique_ratio == 1.0:
                return 'identifier'
            if set(eval_series.unique()).issubset({0, 1}) and total_valid > 5:
                return 'categorical'
            return 'numerical'

        # Check if string/object column contains formatted numbers
        if series.dtype == 'object' or isinstance(series.dtype, pd.StringDtype) or str(series.dtype) in ('str', 'string'):
            cleaned = eval_series.astype(str).str.strip().str.replace(r'[$€£¥₹,% ]', '', regex=True)
            cleaned = cleaned.str.replace(r'^(?:Rs\.?|INR|USD|EUR|GBP)\s*', '', regex=True, case=False)
            cleaned = cleaned.str.replace(r'^\((.*)\)$', r'-\1', regex=True)
            coerced = pd.to_numeric(cleaned, errors='coerce')
            if coerced.notnull().sum() / eval_len >= 0.70:
                if is_id_name and unique_ratio == 1.0:
                    return 'identifier'
                return 'numerical'

        # 4. Categorical vs Text check
        if unique_ratio < 0.4 or unique_count <= 40:
            return 'categorical'
        else:
            return 'text'

    @classmethod
    def calculate_health_score(cls, df):
        """
        Calculates an overall dataset health score (0-100%).
        Considers missing values, duplicate rows, empty columns, and data consistency.
        """
        total_rows = len(df)
        total_cols = len(df.columns)
        if total_rows == 0 or total_cols == 0:
            return 0.0

        total_cells = total_rows * total_cols
        missing_cells = int(df.isna().sum().sum())
        missing_ratio = missing_cells / total_cells if total_cells > 0 else 0.0

        if total_rows > 50_000:
            sample_n = 50_000
            dup_sample = int(df.head(sample_n).duplicated().sum())
            duplicate_ratio = dup_sample / sample_n
        else:
            duplicate_rows = int(df.duplicated().sum())
            duplicate_ratio = duplicate_rows / total_rows if total_rows > 0 else 0.0

        empty_cols = int((df.isna().sum() == total_rows).sum())

        # Baseline score: 100
        score = 100.0
        # Missing values penalty: up to 40 pts
        score -= min(40.0, missing_ratio * 100.0 * 0.8)
        # Duplicate rows penalty: up to 30 pts
        score -= min(30.0, duplicate_ratio * 100.0 * 1.5)
        # Empty columns penalty: 10 pts per empty column up to 30
        score -= min(30.0, empty_cols * 10.0)

        return round(max(5.0, min(100.0, score)), 1)

    @classmethod
    def detect_domain(cls, df):
        """
        Infers the dataset domain (Sales, Student, HR, Finance, Attendance, or General).
        """
        col_names = " ".join([str(col).lower() for col in df.columns])
        best_domain = "General Tabular Dataset"
        highest_score = 0
        best_info = {
            'domain': best_domain,
            'icon': 'fa-solid fa-table',
            'confidence': 60,
            'recommended_analyses': [
                'Summary Statistics & Distributions',
                'Correlation & Pattern Matrix',
                'Categorical Group Breakdown',
                'Outlier Detection'
            ]
        }

        for domain_name, data in cls.DOMAIN_KEYWORDS.items():
            matches = 0
            for kw in data['keywords']:
                if kw in col_names:
                    matches += 1
            if matches > highest_score:
                highest_score = matches
                conf = min(98, 50 + (matches * 12))
                best_info = {
                    'domain': domain_name,
                    'icon': data['icon'],
                    'confidence': conf,
                    'recommended_analyses': data['recommended_analyses']
                }

        return best_info

    @classmethod
    def profile_dataset(cls, file_path, preview_limit=15):
        """
        Full dataset profiling pipeline.
        Returns complete metadata, column classifications, statistics, and preview rows.
        """
        df, encoding, delimiter = cls.load_dataframe(file_path)
        
        file_size_bytes = os.path.getsize(file_path)
        if file_size_bytes < 1024:
            file_size_fmt = f"{file_size_bytes} B"
        elif file_size_bytes < 1024 * 1024:
            file_size_fmt = f"{file_size_bytes / 1024:.1f} KB"
        else:
            file_size_fmt = f"{file_size_bytes / (1024 * 1024):.2f} MB"

        total_rows = len(df)
        total_cols = len(df.columns)
        if total_rows > 50_000:
            sample_slice = df.head(20_000)
            memory_usage_bytes = int(sample_slice.memory_usage(deep=True).sum() * (total_rows / 20_000))
            duplicate_rows = int(round((df.head(50_000).duplicated().sum() / 50_000) * total_rows))
        else:
            memory_usage_bytes = int(df.memory_usage(deep=True).sum())
            duplicate_rows = int(df.duplicated().sum())

        if memory_usage_bytes < 1024 * 1024:
            memory_fmt = f"{memory_usage_bytes / 1024:.1f} KB"
        else:
            memory_fmt = f"{memory_usage_bytes / (1024 * 1024):.2f} MB"

        health_score = cls.calculate_health_score(df)
        domain_info = cls.detect_domain(df)

        columns_profile = []
        num_cols = []
        cat_cols = []
        date_cols = []
        id_cols = []

        for col in df.columns:
            series = df[col]
            if isinstance(series, pd.DataFrame):
                series = series.iloc[:, 0]
            col_type = cls.classify_column(df, col)
            null_count = int(series.isna().sum())
            null_pct = round((null_count / total_rows * 100), 1) if total_rows > 0 else 0
            eval_s = series.dropna().head(10_000) if total_rows > 10_000 else series.dropna()
            unique_count = int(eval_s.nunique())
            
            # Top sample values
            top_samples = [str(x) for x in eval_s.unique()[:4]]

            col_meta = {
                'name': col,
                'type': col_type,
                'null_count': null_count,
                'null_percentage': null_pct,
                'unique_count': unique_count,
                'sample_values': top_samples
            }
            columns_profile.append(col_meta)

            if col_type == 'numerical':
                num_cols.append(col)
            elif col_type == 'categorical':
                cat_cols.append(col)
            elif col_type == 'datetime':
                date_cols.append(col)
            elif col_type == 'identifier':
                id_cols.append(col)

        # Generate preview rows safely (handling NaN, inf, timestamp)
        preview_df = df.head(preview_limit).copy()
        
        # Format datetimes and convert NaN to None
        for c in preview_df.columns:
            if preview_df[c].dtype == 'object':
                preview_df[c] = preview_df[c].astype(str).replace({'nan': '', 'None': ''})
            else:
                preview_df[c] = preview_df[c].replace({np.nan: None, np.inf: None, -np.inf: None})

        preview_records = preview_df.to_dict(orient='records')
        # Clean any remaining NaNs in python objects
        cleaned_preview = []
        for row in preview_records:
            cleaned_row = {}
            for k, v in row.items():
                if pd.isna(v) or v is None:
                    cleaned_row[k] = "-"
                elif isinstance(v, float):
                    cleaned_row[k] = round(v, 2)
                else:
                    cleaned_row[k] = str(v)
            cleaned_preview.append(cleaned_row)

        return {
            'file_name': os.path.basename(file_path),
            'file_size': file_size_fmt,
            'file_size_bytes': file_size_bytes,
            'encoding': encoding,
            'delimiter': delimiter,
            'total_rows': total_rows,
            'total_columns': total_cols,
            'memory_usage': memory_fmt,
            'duplicate_rows': duplicate_rows,
            'health_score': health_score,
            'domain': domain_info,
            'columns': columns_profile,
            'column_counts': {
                'numerical': len(num_cols),
                'categorical': len(cat_cols),
                'datetime': len(date_cols),
                'identifier': len(id_cols),
                'total': total_cols
            },
            'numerical_columns': num_cols,
            'categorical_columns': cat_cols,
            'datetime_columns': date_cols,
            'identifier_columns': id_cols,
            'preview_rows': cleaned_preview
        }
