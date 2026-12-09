"""
ShopScope High-Scale Streaming CSV Analytics Engine
Handles datasets with 1,000,000+ rows and 100+ columns in O(1) memory
using chunked Pandas ingestion and vectorized NumPy BLAS accumulators.
"""
import os
import math
from collections import Counter
import numpy as np
import pandas as pd

from services.csv_detector import CSVDetector
from services.csv_analyzer import CSVAnalyzer


class CSVStreamingEngine:
    """
    Single-pass streaming profiler, statistical engine, and exact Pearson
    correlation matrix calculator for massive CSV datasets.
    """

    CHUNK_SIZE = 100_000
    MAX_SAMPLE_ROWS = 10_000
    MAX_HEATMAP_COLS = 20

    @staticmethod
    def deduplicate_columns(raw_cols):
        """Sanitizes and guarantees unique column names so df[col] is always a Series."""
        seen = {}
        clean_cols = []
        for i, col in enumerate(raw_cols):
            base = str(col).replace('\ufeff', '').strip().strip('"').strip("'")
            if not base or base.lower().startswith('unnamed:'):
                base = f"Column_{i + 1}"
            if base in seen:
                seen[base] += 1
                unique_name = f"{base}_{seen[base]}"
            else:
                seen[base] = 1
                unique_name = base
            clean_cols.append(unique_name)
        return clean_cols

    @staticmethod
    def _coerce_numeric_series(series):
        """Fast numeric coercion supporting currency symbols, commas, and percentages."""
        if pd.api.types.is_bool_dtype(series):
            return series.astype(np.float64)
        if pd.api.types.is_numeric_dtype(series):
            return pd.to_numeric(series, errors='coerce').astype(np.float64)

        cleaned = series.astype(str).str.strip()
        cleaned = cleaned.str.replace(r'[$€£¥₹,\s%]', '', regex=True)
        cleaned = cleaned.str.replace(r'^(?:Rs\.?|INR|USD|EUR|GBP)\s*', '', regex=True, case=False)
        cleaned = cleaned.str.replace(r'^\((.*)\)$', r'-\1', regex=True)
        return pd.to_numeric(cleaned, errors='coerce').astype(np.float64)

    @classmethod
    def analyze_csv_file(cls, file_path, preview_limit=15):
        """
        Streams a CSV file in chunks and returns a complete analytics bundle:
        {
          'profile': ...,
          'stats_summary': [...],
          'cat_summary': [...],
          'correlations': {...},
          'kpis': [...],
          'insights': [...],
          'sample_df': DataFrame (up to MAX_SAMPLE_ROWS)
        }
        """
        encoding, delimiter = CSVDetector.detect_encoding_and_delimiter(file_path)
        file_size_bytes = os.path.getsize(file_path)
        if file_size_bytes < 1024:
            file_size_fmt = f"{file_size_bytes} B"
        elif file_size_bytes < 1024 * 1024:
            file_size_fmt = f"{file_size_bytes / 1024:.1f} KB"
        else:
            file_size_fmt = f"{file_size_bytes / (1024 * 1024):.2f} MB"

        # Read header + probe chunk first with resilient fallback
        reader = None
        for enc in [encoding, 'utf-8-sig', 'utf-8', 'latin-1', 'cp1252']:
            for sep in [delimiter, ',', ';', '\t', '|']:
                try:
                    reader = pd.read_csv(
                        file_path,
                        encoding=enc,
                        sep=sep,
                        chunksize=cls.CHUNK_SIZE,
                        on_bad_lines='skip',
                        low_memory=True
                    )
                    first_chunk = next(reader, None)
                    if first_chunk is not None and not first_chunk.empty and len(first_chunk.columns) >= 1:
                        encoding = enc
                        delimiter = sep
                        break
                    reader = None
                except Exception:
                    reader = None
                    continue
            if reader is not None and first_chunk is not None:
                break

        if reader is None or first_chunk is None or first_chunk.empty:
            raise ValueError("Could not parse CSV file or dataset has no data rows.")

        clean_cols = cls.deduplicate_columns(first_chunk.columns)
        first_chunk.columns = clean_cols
        first_chunk = first_chunk.dropna(how='all')
        if first_chunk.empty:
            raise ValueError("The uploaded dataset contains headers but no valid data rows.")

        # Coerce string-formatted numeric columns on the first chunk to detect true semantic types
        probe_df = first_chunk.head(5000).copy()
        num_coerce_cols = set()
        for col in clean_cols:
            s = probe_df[col]
            if pd.api.types.is_numeric_dtype(s):
                continue
            non_null = s.dropna()
            if len(non_null) == 0:
                continue
            coerced = cls._coerce_numeric_series(non_null.head(500))
            if coerced.notna().sum() / min(len(non_null), 500) >= 0.70:
                num_coerce_cols.add(col)
                probe_df[col] = cls._coerce_numeric_series(probe_df[col])

        # Classify columns from probe_df
        columns_profile = []
        num_cols = []
        cat_cols = []
        date_cols = []
        id_cols = []
        for col in clean_cols:
            col_type = CSVDetector.classify_column(probe_df, col)
            if col_type == 'numerical':
                num_cols.append(col)
            elif col_type == 'categorical':
                cat_cols.append(col)
            elif col_type == 'datetime':
                date_cols.append(col)
            elif col_type == 'identifier':
                id_cols.append(col)

            columns_profile.append({
                'name': col,
                'type': col_type,
                'null_count': 0,
                'null_percentage': 0.0,
                'unique_count': int(probe_df[col].dropna().nunique()),
                'sample_values': [str(x) for x in probe_df[col].dropna().unique()[:4]]
            })

        # Accumulators for exact full-dataset streaming analytics
        total_rows = 0
        total_cols = len(clean_cols)
        col_missing = {c: 0 for c in clean_cols}

        # Numeric BLAS accumulators
        k = len(num_cols)
        if k > 0:
            has_any_nan_num = np.zeros(k, dtype=bool)
            exact_counts = np.zeros(k, dtype=np.int64)
            exact_sums = np.zeros(k, dtype=np.float64)
            exact_sum_sq = np.zeros(k, dtype=np.float64)
            exact_mins = np.full(k, np.inf, dtype=np.float64)
            exact_maxs = np.full(k, -np.inf, dtype=np.float64)
            # Pairwise accumulators for exact correlation even when NaNs exist
            pair_n = np.zeros((k, k), dtype=np.float64)
            pair_sum_y = np.zeros((k, k), dtype=np.float64)
            pair_sum_y2 = np.zeros((k, k), dtype=np.float64)
            pair_xty = np.zeros((k, k), dtype=np.float64)

        # Categorical counters (track up to first 12 categorical cols)
        tracked_cat_cols = cat_cols[:12]
        cat_counters = {c: Counter() for c in tracked_cat_cols}

        # Stratified sample buffer (keeps memory small for percentiles/IQR/UI preview)
        sample_chunks = []
        sample_rows_collected = 0
        preview_rows = []
        chunk_index = 0
        dup_estimate_ratio = float(probe_df.duplicated().sum()) / max(1, len(probe_df))

        def process_chunk(chunk_df):
            nonlocal total_rows, sample_rows_collected, preview_rows, chunk_index
            nonlocal exact_counts, exact_sums, exact_sum_sq, exact_mins, exact_maxs
            nonlocal pair_n, pair_sum_y, pair_sum_y2, pair_xty
            chunk_df.columns = clean_cols
            chunk_df = chunk_df.dropna(how='all')
            n_chunk = len(chunk_df)
            if n_chunk == 0:
                return

            total_rows += n_chunk

            # Missing cell tracking (vectorized)
            na_counts = chunk_df.isna().sum()
            for col in clean_cols:
                col_missing[col] += int(na_counts[col])

            # Coerce string-numeric columns if needed
            for col in num_coerce_cols:
                if col in chunk_df.columns and not pd.api.types.is_numeric_dtype(chunk_df[col]):
                    chunk_df[col] = cls._coerce_numeric_series(chunk_df[col])

            # Preview rows from very first chunk
            if chunk_index == 0 and not preview_rows:
                prev = chunk_df.head(preview_limit).copy()
                for row in prev.to_dict(orient='records'):
                    cleaned_row = {}
                    for rk, rv in row.items():
                        if pd.isna(rv) or rv is None:
                            cleaned_row[rk] = "-"
                        elif isinstance(rv, float):
                            cleaned_row[rk] = round(rv, 2)
                        else:
                            cleaned_row[rk] = str(rv)
                    preview_rows.append(cleaned_row)

            # Collect representative sample across chunks (up to MAX_SAMPLE_ROWS)
            if sample_rows_collected < cls.MAX_SAMPLE_ROWS:
                take_n = min(1000, cls.MAX_SAMPLE_ROWS - sample_rows_collected, n_chunk)
                if n_chunk > take_n:
                    step = max(1, n_chunk // take_n)
                    sampled_part = chunk_df.iloc[::step].head(take_n).copy()
                else:
                    sampled_part = chunk_df.copy()
                sample_chunks.append(sampled_part)
                sample_rows_collected += len(sampled_part)

            # Exact numeric stats & pairwise Pearson accumulators via NumPy BLAS
            if k > 0:
                arr = chunk_df[num_cols].to_numpy(dtype=np.float64, copy=True)
                arr[~np.isfinite(arr)] = np.nan
                nan_mask = np.isnan(arr)
                if not nan_mask.any():
                    exact_counts += n_chunk
                    col_s = arr.sum(axis=0)
                    col_s2 = np.einsum('ij,ij->j', arr, arr)
                    exact_sums += col_s
                    exact_sum_sq += col_s2
                    exact_mins = np.minimum(exact_mins, arr.min(axis=0))
                    exact_maxs = np.maximum(exact_maxs, arr.max(axis=0))

                    pair_n += float(n_chunk)
                    pair_sum_y += col_s[np.newaxis, :]
                    pair_sum_y2 += col_s2[np.newaxis, :]
                    pair_xty += arr.T @ arr
                else:
                    valid_m = (~nan_mask).astype(np.float64)
                    arr0 = np.where(nan_mask, 0.0, arr)
                    c_cnt = valid_m.sum(axis=0).astype(np.int64)
                    exact_counts += c_cnt
                    exact_sums += arr0.sum(axis=0)
                    arr0_sq = arr0 * arr0
                    exact_sum_sq += arr0_sq.sum(axis=0)

                    # Safe min/max ignoring NaNs
                    with np.errstate(all='ignore'):
                        c_min = np.nanmin(arr, axis=0)
                        c_max = np.nanmax(arr, axis=0)
                    valid_cols = c_cnt > 0
                    exact_mins[valid_cols] = np.minimum(exact_mins[valid_cols], c_min[valid_cols])
                    exact_maxs[valid_cols] = np.maximum(exact_maxs[valid_cols], c_max[valid_cols])

                    pair_n += valid_m.T @ valid_m
                    pair_sum_y += valid_m.T @ arr0
                    pair_sum_y2 += valid_m.T @ arr0_sq
                    pair_xty += arr0.T @ arr0

            # Categorical counts
            for col in tracked_cat_cols:
                vc = chunk_df[col].astype(str).replace({'nan': 'Missing', 'None': 'Missing'}).value_counts()
                counter = cat_counters[col]
                if len(counter) < 5000:
                    for val_k, val_cnt in vc.items():
                        counter[val_k] += int(val_cnt)
                else:
                    # Only update already-tracked frequent categories to keep memory bounded
                    for val_k, val_cnt in vc.items():
                        if val_k in counter:
                            counter[val_k] += int(val_cnt)

            chunk_index += 1

        # Process chunk 0 and stream remaining chunks
        process_chunk(first_chunk)
        for next_chunk in reader:
            process_chunk(next_chunk)

        sample_df = pd.concat(sample_chunks, ignore_index=True) if sample_chunks else first_chunk.head(1000)

        # Update column missing percentages
        total_missing_cells = sum(col_missing.values())
        empty_cols = 0
        for col_meta in columns_profile:
            cname = col_meta['name']
            mc = col_missing[cname]
            col_meta['null_count'] = mc
            col_meta['null_percentage'] = round((mc / total_rows * 100), 1) if total_rows > 0 else 0.0
            if mc == total_rows:
                empty_cols += 1

        # Health score using exact missing/empty counts + sampled duplicate estimate
        total_cells = total_rows * total_cols
        missing_ratio = total_missing_cells / total_cells if total_cells > 0 else 0.0
        est_duplicates = int(round(dup_estimate_ratio * total_rows))
        score = 100.0
        score -= min(40.0, missing_ratio * 100.0 * 0.8)
        score -= min(30.0, dup_estimate_ratio * 100.0 * 1.5)
        score -= min(30.0, empty_cols * 10.0)
        health_score = round(max(5.0, min(100.0, score)), 1)

        domain_info = CSVDetector.detect_domain(probe_df)
        est_mem_bytes = int(probe_df.memory_usage(deep=True).sum() * (total_rows / max(1, len(probe_df))))
        memory_fmt = f"{est_mem_bytes / 1024:.1f} KB" if est_mem_bytes < 1024 * 1024 else f"{est_mem_bytes / (1024 * 1024):.2f} MB"

        profile = {
            'file_name': os.path.basename(file_path),
            'file_size': file_size_fmt,
            'file_size_bytes': file_size_bytes,
            'encoding': encoding,
            'delimiter': delimiter,
            'total_rows': int(total_rows),
            'total_columns': int(total_cols),
            'memory_usage': memory_fmt,
            'duplicate_rows': est_duplicates,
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
            'preview_rows': preview_rows,
            'is_streaming_large': True
        }

        # Build exact + sample-enhanced statistics summary
        stats_summary = []
        for idx, col in enumerate(num_cols):
            cnt = int(exact_counts[idx])
            if cnt == 0:
                continue
            mean_val = float(exact_sums[idx] / cnt)
            var_val = float(max(0.0, (exact_sum_sq[idx] - (exact_sums[idx] ** 2) / cnt) / (cnt - 1))) if cnt > 1 else 0.0
            std_val = math.sqrt(var_val)
            min_val = float(exact_mins[idx]) if np.isfinite(exact_mins[idx]) else 0.0
            max_val = float(exact_maxs[idx]) if np.isfinite(exact_maxs[idx]) else 0.0

            # Quantiles, IQR, mode, skewness from stratified sample
            sample_stats = CSVAnalyzer.get_numerical_statistics(sample_df, col)
            if sample_stats:
                sample_stats['count'] = cnt
                sample_stats['mean'] = round(mean_val, 2)
                sample_stats['sum'] = round(float(exact_sums[idx]), 2)
                sample_stats['min'] = round(min_val, 2)
                sample_stats['max'] = round(max_val, 2)
                sample_stats['range'] = round(max_val - min_val, 2)
                sample_stats['std_dev'] = round(std_val, 2)
                sample_stats['variance'] = round(var_val, 2)
                stats_summary.append(sample_stats)

        # Build categorical summary from full-dataset counters
        cat_summary = []
        for col in tracked_cat_cols:
            counter = cat_counters[col]
            if not counter:
                continue
            most_common = counter.most_common(5)
            mf_val, mf_cnt = most_common[0]
            top_cats = [{
                'category': str(v),
                'value': str(v),
                'count': int(c),
                'percentage': round((c / total_rows * 100), 2) if total_rows > 0 else 0.0
            } for v, c in most_common]
            cat_summary.append({
                'column': col,
                'total_count': int(total_rows),
                'unique_count': len(counter),
                'top_categories': top_cats,
                'most_frequent': str(mf_val),
                'most_frequent_count': int(mf_cnt),
                'mode': str(mf_val),
                'mode_count': int(mf_cnt),
                'mode_percentage': round((mf_cnt / total_rows * 100), 1) if total_rows > 0 else 0.0
            })

        # Compute exact Pearson Correlation Matrix from pairwise BLAS accumulators
        correlations = cls._build_correlation_payload_from_accumulators(
            num_cols, pair_n, pair_sum_y, pair_sum_y2, pair_xty
        ) if k >= 2 else {'columns': [], 'matrix': [], 'top_correlations': [], 'total_numeric_columns': k}

        # Domain KPIs & Insights on sample_df scaled with full-dataset numbers
        kpis = CSVAnalyzer.compute_domain_kpis(sample_df, domain_info.get('domain', 'General'))
        # Patch total records KPI if present, or prepend if general
        if kpis:
            for kp in kpis:
                if kp.get('label') == 'Total Records':
                    kp['value'] = f"{total_rows:,}"
        else:
            kpis = [
                {'label': 'Total Records', 'value': f"{total_rows:,}", 'subtext': 'Streamed rows processed', 'icon': 'fa-solid fa-list-ol'},
                {'label': 'Attributes', 'value': f"{total_cols:,}", 'subtext': 'Columns parsed', 'icon': 'fa-solid fa-columns'},
                {'label': 'Numeric Attributes', 'value': f"{len(num_cols):,}", 'subtext': 'Metrics available for stats', 'icon': 'fa-solid fa-hashtag'},
                {'label': 'Data Health', 'value': f"{health_score}%", 'subtext': 'Integrity score', 'icon': 'fa-solid fa-shield-halved'}
            ]

        insights = cls._build_streaming_insights(
            total_rows, total_cols, health_score, domain_info, stats_summary, cat_summary, correlations
        )

        return {
            'profile': profile,
            'stats_summary': stats_summary,
            'cat_summary': cat_summary,
            'correlations': correlations,
            'kpis': kpis,
            'insights': insights,
            'sample_df': sample_df
        }

    @classmethod
    def _build_correlation_payload_from_accumulators(cls, num_cols, pair_n, pair_sum_y, pair_sum_y2, pair_xty):
        """Computes exact Pearson r matrix across all numerical columns cleanly."""
        k = len(num_cols)
        # pair_sum_x[i, j] is sum of col i where col i and col j are both valid = pair_sum_y.T[i, j]
        pair_sum_x = pair_sum_y.T
        pair_sum_x2 = pair_sum_y2.T

        with np.errstate(all='ignore'):
            num = pair_n * pair_xty - pair_sum_x * pair_sum_y
            var_x = pair_n * pair_sum_x2 - pair_sum_x * pair_sum_x
            var_y = pair_n * pair_sum_y2 - pair_sum_y * pair_sum_y
            denom = np.sqrt(np.maximum(0.0, var_x) * np.maximum(0.0, var_y))
            r_mat = np.where((pair_n > 1) & (denom > 1e-12), num / denom, 0.0)
            r_mat = np.clip(r_mat, -1.0, 1.0)
            np.fill_diagonal(r_mat, 1.0)

        # Rank all unique pairs cleanly
        pairs = []
        col_max_abs = np.zeros(k, dtype=np.float64)
        for i in range(k):
            for j in range(i + 1, k):
                val = float(r_mat[i, j])
                if math.isnan(val):
                    val = 0.0
                abs_v = abs(val)
                if abs_v > col_max_abs[i]:
                    col_max_abs[i] = abs_v
                if abs_v > col_max_abs[j]:
                    col_max_abs[j] = abs_v
                rel = (
                    'Strong Positive' if val >= 0.7 else
                    'Moderate Positive' if val >= 0.3 else
                    'Strong Negative' if val <= -0.7 else
                    'Moderate Negative' if val <= -0.3 else
                    'Weak / None'
                )
                pairs.append({
                    'col1': num_cols[i],
                    'col2': num_cols[j],
                    'correlation': round(val, 3),
                    'abs_correlation': abs_v,
                    'relationship': rel
                })

        pairs.sort(key=lambda x: x['abs_correlation'], reverse=True)

        # Cap heatmap matrix to top MAX_HEATMAP_COLS most informative columns for smooth browser rendering
        if k > cls.MAX_HEATMAP_COLS:
            top_indices = sorted(np.argsort(-col_max_abs)[:cls.MAX_HEATMAP_COLS].tolist())
        else:
            top_indices = list(range(k))

        display_cols = [num_cols[i] for i in top_indices]
        matrix = [
            [round(float(r_mat[i, j]), 3) for j in top_indices]
            for i in top_indices
        ]

        return {
            'columns': display_cols,
            'all_numeric_columns': num_cols,
            'total_numeric_columns': k,
            'total_pairs_evaluated': len(pairs),
            'matrix': matrix,
            'top_correlations': pairs[:12]
        }

    @staticmethod
    def _build_streaming_insights(total_rows, total_cols, health_score, domain_info, stats_summary, cat_summary, correlations):
        domain_name = domain_info.get('domain', 'General') if isinstance(domain_info, dict) else str(domain_info)
        insights = [{
            'type': 'Data Health & Scope',
            'badge': 'success' if health_score >= 90 else ('warning' if health_score >= 70 else 'danger'),
            'icon': 'fa-solid fa-shield-halved',
            'title': f"Dataset Overview: {total_rows:,} records across {total_cols} attributes",
            'text': f"Streamed and analyzed <strong>{total_rows:,}</strong> rows × <strong>{total_cols}</strong> columns as <strong>{domain_name}</strong> (Health Score: <strong>{health_score}%</strong>)."
        }]

        for st in stats_summary[:5]:
            if st.get('outlier_count', 0) > 0:
                insights.append({
                    'type': 'Statistical Anomaly',
                    'badge': 'warning',
                    'icon': 'fa-solid fa-triangle-exclamation',
                    'title': f"Outliers Detected in {st['column']}: {st['outlier_percentage']}% of sampled observations",
                    'text': f"IQR bounds [{st['lower_bound']:,.2f} to {st['upper_bound']:,.2f}] highlight extreme values relative to Mean ({st['mean']:,.2f}) vs Median ({st['median']:,.2f})."
                })
                break

        if cat_summary:
            cs = cat_summary[0]
            insights.append({
                'type': 'Dominant Category',
                'badge': 'primary',
                'icon': 'fa-solid fa-bullseye',
                'title': f"Top segment in {cs['column']}: {cs['mode']} ({cs['mode_percentage']}%)",
                'text': f"Across all <strong>{total_rows:,}</strong> records, <strong>{cs['mode']}</strong> appears <strong>{cs['mode_count']:,}</strong> times across <strong>{cs['unique_count']}</strong> distinct categories."
            })

        top_corrs = correlations.get('top_correlations', []) if correlations else []
        if top_corrs:
            strongest = top_corrs[0]
            insights.append({
                'type': 'Correlation Finding',
                'badge': 'info',
                'icon': 'fa-solid fa-link',
                'title': f"Strongest Pairwise Correlation: {strongest['col1']} & {strongest['col2']} (r = {strongest['correlation']})",
                'text': f"Evaluated <strong>{correlations.get('total_pairs_evaluated', 0):,}</strong> numerical pairs across <strong>{correlations.get('total_numeric_columns', 0)}</strong> metrics ({strongest['relationship']})."
            })

        return insights

    @classmethod
    def streaming_group_aggregation(cls, file_path, group_col, value_col, agg_func='sum'):
        """Runs exact group-by aggregation over massive CSVs reading only 2 columns in chunks."""
        encoding, delimiter = CSVDetector.detect_encoding_and_delimiter(file_path)
        agg_func = (agg_func or 'sum').lower()
        if agg_func not in ['sum', 'mean', 'count', 'min', 'max', 'std']:
            agg_func = 'sum'

        # Read header first to map deduplicated column name back to column index
        head_df = pd.read_csv(file_path, encoding=encoding, sep=delimiter, nrows=0, on_bad_lines='skip')
        clean_cols = cls.deduplicate_columns(head_df.columns)
        if group_col not in clean_cols or value_col not in clean_cols:
            raise ValueError("Grouping or value column not present in dataset.")

        g_idx = clean_cols.index(group_col)
        v_idx = clean_cols.index(value_col)
        usecols_idx = sorted(list({g_idx, v_idx}))

        sums = Counter()
        counts = Counter()
        mins = {}
        maxs = {}

        for chunk in pd.read_csv(
            file_path,
            encoding=encoding,
            sep=delimiter,
            usecols=usecols_idx,
            chunksize=cls.CHUNK_SIZE,
            on_bad_lines='skip'
        ):
            if g_idx == v_idx:
                g_series = chunk.iloc[:, 0]
                v_series = chunk.iloc[:, 0]
            elif g_idx < v_idx:
                g_series = chunk.iloc[:, 0]
                v_series = chunk.iloc[:, 1]
            else:
                v_series = chunk.iloc[:, 0]
                g_series = chunk.iloc[:, 1]

            work = pd.DataFrame({'g': g_series.astype(str), 'v': v_series})
            if agg_func != 'count':
                work['v'] = cls._coerce_numeric_series(work['v'])
                work = work.dropna(subset=['v'])
                if work.empty:
                    continue
                grp = work.groupby('g')['v']
                for cat, val in grp.sum().items():
                    sums[cat] += float(val)
                for cat, val in grp.count().items():
                    counts[cat] += int(val)
                for cat, val in grp.min().items():
                    mins[cat] = min(mins[cat], float(val)) if cat in mins else float(val)
                for cat, val in grp.max().items():
                    maxs[cat] = max(maxs[cat], float(val)) if cat in maxs else float(val)
            else:
                work = work.dropna(subset=['v'])
                for cat, val in work.groupby('g')['v'].count().items():
                    counts[cat] += int(val)

        if agg_func == 'count' or (not sums and counts):
            agg_func = 'count'
            final_map = dict(counts)
        elif agg_func == 'mean':
            final_map = {k: sums[k] / counts[k] for k in sums if counts[k] > 0}
        elif agg_func == 'min':
            final_map = mins
        elif agg_func == 'max':
            final_map = maxs
        else:
            final_map = dict(sums)

        sorted_items = sorted(final_map.items(), key=lambda x: x[1], reverse=True)
        total_val = sum(v for _, v in sorted_items) if agg_func in ('sum', 'count') else None
        results = []
        for cat, val in sorted_items[:100]:
            val_f = round(float(val), 2)
            pct = round((val_f / total_val * 100), 2) if total_val and total_val > 0 else None
            results.append({'category': str(cat), 'value': val_f, 'percentage': pct})

        return {
            'group_by_column': group_col,
            'value_column': value_col,
            'aggregation_function': agg_func,
            'results': results
        }
