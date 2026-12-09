"""
ShopScope CSV Statistical & Analytical Engine
Computes comprehensive descriptive statistics, IQR outlier detection,
frequency distributions, group-by aggregations, correlation matrices,
time-series trend metrics, and domain-specific KPI aggregations using Pandas and NumPy.
"""
import os
import math
import pandas as pd
import numpy as np
from services.csv_detector import CSVDetector

class CSVAnalyzer:
    """
    Statistical computation engine for structured tabular datasets.
    """

    @staticmethod
    def _clean_numeric_series(raw_series):
        """Coerces a raw Series (or single-col DataFrame) to finite float Series."""
        if isinstance(raw_series, pd.DataFrame):
            raw_series = raw_series.iloc[:, 0]
        if pd.api.types.is_bool_dtype(raw_series):
            ser = raw_series.astype(float)
        elif pd.api.types.is_numeric_dtype(raw_series):
            ser = pd.to_numeric(raw_series, errors='coerce')
        else:
            cleaned = raw_series.astype(str).str.strip().str.replace(r'[$€£¥₹,% ]', '', regex=True)
            cleaned = cleaned.str.replace(r'^(?:Rs\.?|INR|USD|EUR|GBP)\s*', '', regex=True, case=False)
            cleaned = cleaned.str.replace(r'^\((.*)\)$', r'-\1', regex=True)
            ser = pd.to_numeric(cleaned, errors='coerce')
        return ser.replace([np.inf, -np.inf], np.nan)

    @classmethod
    def get_numerical_statistics(cls, df, column_name):
        """
        Calculates detailed descriptive statistics and IQR outliers for a numerical column.
        """
        if column_name not in df.columns:
            raise ValueError(f"Column '{column_name}' not found in dataset.")

        series = cls._clean_numeric_series(df[column_name]).dropna()

        n = len(series)
        if n == 0:
            return None

        def _safe_float(v, default=0.0):
            try:
                f = float(v)
                return default if (math.isnan(f) or math.isinf(f)) else f
            except Exception:
                return default

        mean_val = _safe_float(series.mean())
        median_val = _safe_float(series.median())
        min_val = _safe_float(series.min())
        max_val = _safe_float(series.max())
        val_range = _safe_float(max_val - min_val)
        sum_val = _safe_float(series.sum())

        std_val = _safe_float(series.std(ddof=1)) if n > 1 else 0.0
        var_val = _safe_float(series.var(ddof=1)) if n > 1 else 0.0

        # Mode
        mode_series = series.mode()
        mode_val = _safe_float(mode_series.iloc[0], median_val) if not mode_series.empty else median_val

        # Quartiles
        q1 = _safe_float(series.quantile(0.25))
        q2 = _safe_float(series.quantile(0.50))
        q3 = _safe_float(series.quantile(0.75))
        iqr = _safe_float(q3 - q1)

        # IQR Outliers
        lower_bound = q1 - (1.5 * iqr)
        upper_bound = q3 + (1.5 * iqr)
        outliers_series = series[(series < lower_bound) | (series > upper_bound)]
        outlier_count = int(len(outliers_series))
        outlier_pct = round((outlier_count / n) * 100, 2) if n > 0 else 0.0

        # Skewness
        skewness = _safe_float(series.skew(), 0.0) if n > 2 else 0.0

        # Distribution Shape
        if abs(skewness) < 0.5:
            skew_desc = "Fairly Symmetrical"
        elif skewness > 0.5:
            skew_desc = "Positively Skewed (Right-tailed)"
        else:
            skew_desc = "Negatively Skewed (Left-tailed)"

        return {
            'column': column_name,
            'count': n,
            'sum': round(sum_val, 2),
            'mean': round(mean_val, 2),
            'median': round(median_val, 2),
            'mode': round(mode_val, 2),
            'min': round(min_val, 2),
            'max': round(max_val, 2),
            'range': round(val_range, 2),
            'std_dev': round(std_val, 2),
            'variance': round(var_val, 2),
            'q1': round(q1, 2),
            'q2': round(q2, 2),
            'q3': round(q3, 2),
            'iqr': round(iqr, 2),
            'lower_bound': round(lower_bound, 2),
            'upper_bound': round(upper_bound, 2),
            'outlier_count': outlier_count,
            'outlier_percentage': outlier_pct,
            'outlier_values': [round(_safe_float(x), 2) for x in outliers_series.head(10).tolist()],
            'skewness': round(skewness, 2),
            'skew_description': skew_desc
        }

    @classmethod
    def get_categorical_summary(cls, df, column_name, top_n=10):
        """
        Calculates category frequencies, proportions, and uniqueness metrics.
        """
        if column_name not in df.columns:
            raise ValueError(f"Column '{column_name}' not found in dataset.")

        series = df[column_name].astype(str).replace({'nan': 'Missing', 'None': 'Missing'})
        total_count = len(series)
        val_counts = series.value_counts()
        unique_count = int(series.nunique())

        top_categories = []
        for cat, count in val_counts.head(top_n).items():
            pct = round((count / total_count * 100), 2) if total_count > 0 else 0
            top_categories.append({
                'category': str(cat),
                'count': int(count),
                'percentage': pct
            })

        return {
            'column': column_name,
            'total_count': total_count,
            'unique_count': unique_count,
            'top_categories': top_categories,
            'most_frequent': str(val_counts.index[0]) if not val_counts.empty else None,
            'most_frequent_count': int(val_counts.iloc[0]) if not val_counts.empty else 0
        }

    @classmethod
    def calculate_group_aggregation(cls, df, group_by_col, value_col, agg_func='sum'):
        """
        Performs group-by aggregation (sum, mean, count, min, max, std) on dataset.
        """
        if group_by_col not in df.columns or value_col not in df.columns:
            raise ValueError("Grouping or value column not present in dataset.")

        valid_df = df.copy()
        agg_func = (agg_func or 'sum').lower()
        if agg_func not in ['sum', 'mean', 'count', 'min', 'max', 'std']:
            agg_func = 'sum'

        if agg_func == 'count':
            # Count observations without requiring numeric conversion
            grouped = valid_df.groupby(group_by_col)[value_col].count()
        else:
            raw_s = valid_df[value_col]
            if pd.api.types.is_numeric_dtype(raw_s):
                valid_df[value_col] = pd.to_numeric(raw_s, errors='coerce')
            else:
                cleaned = raw_s.astype(str).str.strip().str.replace(r'[$€£¥₹,% ]', '', regex=True)
                cleaned = cleaned.str.replace(r'^(?:Rs\.?|INR|USD|EUR|GBP)\s*', '', regex=True, case=False)
                cleaned = cleaned.str.replace(r'^\((.*)\)$', r'-\1', regex=True)
                valid_df[value_col] = pd.to_numeric(cleaned, errors='coerce')

            valid_df = valid_df.dropna(subset=[value_col])
            if valid_df.empty or len(valid_df) == 0:
                # Fallback to count if no numeric values could be parsed
                agg_func = 'count'
                grouped = df.groupby(group_by_col)[value_col].count()
            elif agg_func == 'sum':
                grouped = valid_df.groupby(group_by_col)[value_col].sum()
            elif agg_func == 'mean':
                grouped = valid_df.groupby(group_by_col)[value_col].mean()
            elif agg_func == 'min':
                grouped = valid_df.groupby(group_by_col)[value_col].min()
            elif agg_func == 'max':
                grouped = valid_df.groupby(group_by_col)[value_col].max()
            elif agg_func == 'std':
                grouped = valid_df.groupby(group_by_col)[value_col].std().fillna(0)

        # Sort descending
        grouped = grouped.sort_values(ascending=False)

        total_value = float(grouped.sum()) if agg_func in ['sum', 'count'] else None

        results = []
        for cat, val in grouped.items():
            val_float = round(float(val), 2)
            pct = round((val_float / total_value * 100), 2) if total_value and total_value > 0 else None
            results.append({
                'category': str(cat),
                'value': val_float,
                'percentage': pct
            })

        return {
            'group_by_column': group_by_col,
            'value_column': value_col,
            'aggregation_function': agg_func,
            'results': results
        }

    @classmethod
    def calculate_correlation_matrix(cls, df, max_heatmap_cols=20):
        """
        Computes Pearson correlation coefficient between all numerical attributes
        using fast vectorized NumPy computation, handling NaNs, Inf, currency strings,
        and 100+ column wide datasets cleanly.
        """
        if df is None or df.empty:
            return {'columns': [], 'matrix': [], 'top_correlations': [], 'total_numeric_columns': 0}

        # Use strided representative sample for ultra-large in-memory DataFrames (>150k rows)
        work_df = df.iloc[::max(1, len(df) // 150_000)] if len(df) > 150_000 else df

        num_series_dict = {}
        seen_names = set()
        for idx, col in enumerate(work_df.columns):
            col_key = str(col)
            if col_key in seen_names:
                continue
            raw_c = work_df[col]
            if isinstance(raw_c, pd.DataFrame):
                raw_c = raw_c.iloc[:, 0]

            if pd.api.types.is_bool_dtype(raw_c):
                converted = raw_c.astype(np.float64)
            elif pd.api.types.is_numeric_dtype(raw_c):
                converted = pd.to_numeric(raw_c, errors='coerce').astype(np.float64)
            else:
                non_null = raw_c.dropna()
                if len(non_null) < 2:
                    continue
                sample_s = non_null.head(500).astype(str).str.strip()
                s_clean = sample_s.str.replace(r'[$€£¥₹,% ]', '', regex=True)
                s_clean = s_clean.str.replace(r'^(?:Rs\.?|INR|USD|EUR|GBP)\s*', '', regex=True, case=False)
                s_clean = s_clean.str.replace(r'^\((.*)\)$', r'-\1', regex=True)
                if pd.to_numeric(s_clean, errors='coerce').notna().sum() / len(sample_s) < 0.5:
                    continue
                cleaned = raw_c.astype(str).str.strip().str.replace(r'[$€£¥₹,% ]', '', regex=True)
                cleaned = cleaned.str.replace(r'^(?:Rs\.?|INR|USD|EUR|GBP)\s*', '', regex=True, case=False)
                cleaned = cleaned.str.replace(r'^\((.*)\)$', r'-\1', regex=True)
                converted = pd.to_numeric(cleaned, errors='coerce').astype(np.float64)

            converted = converted.replace([np.inf, -np.inf], np.nan)
            valid_vals = converted.dropna()
            if len(valid_vals) >= 2 and valid_vals.nunique() > 1:
                num_series_dict[col_key] = converted.to_numpy(dtype=np.float64)
                seen_names.add(col_key)

        cols = list(num_series_dict.keys())
        k = len(cols)
        if k < 2:
            return {'columns': [], 'matrix': [], 'top_correlations': [], 'total_numeric_columns': k}

        # Vectorized pairwise correlation computation using NumPy matrix operations
        arr = np.column_stack([num_series_dict[c] for c in cols])
        nan_mask = np.isnan(arr)
        if not nan_mask.any():
            r_mat = np.corrcoef(arr, rowvar=False)
            r_mat = np.nan_to_num(r_mat, nan=0.0, posinf=1.0, neginf=-1.0)
        else:
            valid_m = (~nan_mask).astype(np.float64)
            arr0 = np.where(nan_mask, 0.0, arr)
            pair_n = valid_m.T @ valid_m
            pair_sum_y = valid_m.T @ arr0
            pair_sum_y2 = valid_m.T @ (arr0 * arr0)
            pair_sum_x = pair_sum_y.T
            pair_sum_x2 = pair_sum_y2.T
            pair_xty = arr0.T @ arr0
            with np.errstate(all='ignore'):
                num = pair_n * pair_xty - pair_sum_x * pair_sum_y
                var_x = pair_n * pair_sum_x2 - pair_sum_x * pair_sum_x
                var_y = pair_n * pair_sum_y2 - pair_sum_y * pair_sum_y
                denom = np.sqrt(np.maximum(0.0, var_x) * np.maximum(0.0, var_y))
                r_mat = np.where((pair_n > 1) & (denom > 1e-12), num / denom, 0.0)
                r_mat = np.nan_to_num(r_mat, nan=0.0, posinf=1.0, neginf=-1.0)

        r_mat = np.clip(r_mat, -1.0, 1.0)
        np.fill_diagonal(r_mat, 1.0)

        # Rank all pairs across ALL numerical columns
        pairs = []
        col_max_abs = np.zeros(k, dtype=np.float64)
        for i in range(k):
            for j in range(i + 1, k):
                val = float(r_mat[i, j])
                if math.isnan(val) or math.isinf(val):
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
                    'col1': cols[i],
                    'col2': cols[j],
                    'correlation': round(val, 3),
                    'abs_correlation': abs_v,
                    'relationship': rel
                })

        pairs.sort(key=lambda x: x['abs_correlation'], reverse=True)

        # Cap displayed heatmap matrix for browser smoothness on wide 100+ column datasets
        if k > max_heatmap_cols:
            display_indices = sorted(np.argsort(-col_max_abs)[:max_heatmap_cols].tolist())
        else:
            display_indices = list(range(k))

        display_cols = [cols[i] for i in display_indices]
        matrix = [
            [round(float(r_mat[i, j]), 3) for j in display_indices]
            for i in display_indices
        ]

        return {
            'columns': display_cols,
            'all_numeric_columns': cols,
            'total_numeric_columns': k,
            'total_pairs_evaluated': len(pairs),
            'matrix': matrix,
            'top_correlations': pairs[:12]
        }

    @classmethod
    def compute_domain_kpis(cls, df, domain_name):
        """
        Computes domain-specific high-level KPIs and business metrics.
        """
        kpis = []
        col_map = {str(c).lower(): c for c in df.columns}

        # 1. Sales & E-Commerce KPIs
        if 'Sales' in domain_name or 'E-Commerce' in domain_name:
            rev_col = next((col_map[c] for c in ['revenue', 'sales', 'total_amount', 'amount'] if c in col_map), None)
            units_col = next((col_map[c] for c in ['units_sold', 'units', 'quantity'] if c in col_map), None)
            profit_col = next((col_map[c] for c in ['profit_margin', 'margin', 'profit'] if c in col_map), None)
            order_col = next((col_map[c] for c in ['order_id', 'id'] if c in col_map), None)

            if rev_col:
                tot_rev = float(pd.to_numeric(df[rev_col], errors='coerce').sum())
                avg_order = float(pd.to_numeric(df[rev_col], errors='coerce').mean())
                kpis.append({'label': 'Total Gross Revenue', 'value': f"${tot_rev:,.2f}", 'subtext': 'Aggregated across all orders', 'icon': 'fa-solid fa-dollar-sign'})
                kpis.append({'label': 'Average Order Value', 'value': f"${avg_order:,.2f}", 'subtext': 'Per recorded order', 'icon': 'fa-solid fa-receipt'})
            if units_col:
                tot_units = int(pd.to_numeric(df[units_col], errors='coerce').sum())
                kpis.append({'label': 'Total Units Sold', 'value': f"{tot_units:,}", 'subtext': 'Volume of items fulfilled', 'icon': 'fa-solid fa-boxes-stacked'})
            if profit_col:
                avg_margin = float(pd.to_numeric(df[profit_col], errors='coerce').mean()) * (100 if df[profit_col].max() <= 1.0 else 1)
                kpis.append({'label': 'Average Profit Margin', 'value': f"{avg_margin:.1f}%", 'subtext': 'Net margin benchmark', 'icon': 'fa-solid fa-chart-line'})

        # 2. Student Performance KPIs
        elif 'Student' in domain_name or 'Academic' in domain_name:
            math_col = next((col_map[c] for c in ['math_score', 'math'] if c in col_map), None)
            sci_col = next((col_map[c] for c in ['science_score', 'science'] if c in col_map), None)
            att_col = next((col_map[c] for c in ['attendance_rate', 'attendance'] if c in col_map), None)
            grade_col = next((col_map[c] for c in ['final_grade', 'grade'] if c in col_map), None)

            if math_col:
                avg_math = float(pd.to_numeric(df[math_col], errors='coerce').mean())
                kpis.append({'label': 'Math Score Avg', 'value': f"{avg_math:.1f}/100", 'subtext': 'Class benchmark', 'icon': 'fa-solid fa-calculator'})
            if sci_col:
                avg_sci = float(pd.to_numeric(df[sci_col], errors='coerce').mean())
                kpis.append({'label': 'Science Score Avg', 'value': f"{avg_sci:.1f}/100", 'subtext': 'Class benchmark', 'icon': 'fa-solid fa-flask-vial'})
            if att_col:
                avg_att = float(pd.to_numeric(df[att_col], errors='coerce').mean())
                kpis.append({'label': 'Average Attendance', 'value': f"{avg_att:.1f}%", 'subtext': 'Overall student attendance', 'icon': 'fa-solid fa-user-check'})
            if grade_col:
                top_grade = df[grade_col].mode()
                top_val = str(top_grade.iloc[0]) if not top_grade.empty else 'N/A'
                kpis.append({'label': 'Modal Final Grade', 'value': top_val, 'subtext': 'Most frequent grade awarded', 'icon': 'fa-solid fa-award'})

        # 3. Employee HR KPIs
        elif 'Employee' in domain_name or 'Attrition' in domain_name:
            sal_col = next((col_map[c] for c in ['monthly_salary', 'salary'] if c in col_map), None)
            attr_col = next((col_map[c] for c in ['attrition', 'left'] if c in col_map), None)
            sat_col = next((col_map[c] for c in ['satisfaction_score', 'satisfaction'] if c in col_map), None)
            years_col = next((col_map[c] for c in ['years_at_company', 'tenure', 'years'] if c in col_map), None)

            if sal_col:
                avg_sal = float(pd.to_numeric(df[sal_col], errors='coerce').mean())
                kpis.append({'label': 'Average Monthly Salary', 'value': f"${avg_sal:,.2f}", 'subtext': 'Across all departments', 'icon': 'fa-solid fa-money-bill-wave'})
            if attr_col:
                attr_count = (df[attr_col].astype(str).str.lower().isin(['yes', '1', 'true'])).sum()
                attr_rate = round((attr_count / len(df)) * 100, 1) if len(df) > 0 else 0
                kpis.append({'label': 'Employee Attrition Rate', 'value': f"{attr_rate}%", 'subtext': f"{attr_count} departed employees", 'icon': 'fa-solid fa-user-xmark'})
            if sat_col:
                avg_sat = float(pd.to_numeric(df[sat_col], errors='coerce').mean())
                kpis.append({'label': 'Avg Satisfaction Score', 'value': f"{avg_sat:.1f}/5.0", 'subtext': 'Internal workplace sentiment', 'icon': 'fa-solid fa-face-smile'})
            if years_col:
                avg_tenure = float(pd.to_numeric(df[years_col], errors='coerce').mean())
                kpis.append({'label': 'Average Company Tenure', 'value': f"{avg_tenure:.1f} Yrs", 'subtext': 'Organizational retention', 'icon': 'fa-solid fa-clock-rotate-left'})

        # 4. Finance KPIs
        elif 'Financial' in domain_name or 'Transaction' in domain_name:
            amt_col = next((col_map[c] for c in ['amount'] if c in col_map), None)
            type_col = next((col_map[c] for c in ['transaction_type', 'type'] if c in col_map), None)
            bal_col = next((col_map[c] for c in ['balance'] if c in col_map), None)

            if amt_col and type_col:
                credit_tot = float(pd.to_numeric(df[df[type_col].astype(str).str.lower() == 'credit'][amt_col], errors='coerce').sum())
                debit_tot = float(pd.to_numeric(df[df[type_col].astype(str).str.lower() == 'debit'][amt_col], errors='coerce').sum())
                kpis.append({'label': 'Total Inflow (Credits)', 'value': f"${credit_tot:,.2f}", 'subtext': 'Total money received', 'icon': 'fa-solid fa-arrow-down-long'})
                kpis.append({'label': 'Total Outflow (Debits)', 'value': f"${debit_tot:,.2f}", 'subtext': 'Total expenditures', 'icon': 'fa-solid fa-arrow-up-long'})
                kpis.append({'label': 'Net Cash Flow', 'value': f"${credit_tot - debit_tot:,.2f}", 'subtext': 'Surplus / Deficit', 'icon': 'fa-solid fa-wallet'})
            if bal_col:
                latest_bal = float(pd.to_numeric(df[bal_col], errors='coerce').iloc[-1]) if not df.empty else 0.0
                kpis.append({'label': 'Ending Book Balance', 'value': f"${latest_bal:,.2f}", 'subtext': 'Latest recorded ledger balance', 'icon': 'fa-solid fa-scale-balanced'})

        # 5. Attendance Records KPIs
        elif 'Attendance' in domain_name or 'Shift' in domain_name:
            hrs_col = next((col_map[c] for c in ['total_hours', 'hours'] if c in col_map), None)
            status_col = next((col_map[c] for c in ['status'] if c in col_map), None)

            if hrs_col:
                avg_hrs = float(pd.to_numeric(df[hrs_col], errors='coerce').mean())
                tot_hrs = float(pd.to_numeric(df[hrs_col], errors='coerce').sum())
                kpis.append({'label': 'Average Shift Hours', 'value': f"{avg_hrs:.1f} hrs", 'subtext': 'Per logged shift', 'icon': 'fa-solid fa-business-time'})
                kpis.append({'label': 'Total Logged Hours', 'value': f"{tot_hrs:,.1f} hrs", 'subtext': 'Cumulative team productive time', 'icon': 'fa-solid fa-clock'})
            if status_col:
                pres_cnt = (df[status_col].astype(str).str.lower() == 'present').sum()
                pres_rate = round((pres_cnt / len(df)) * 100, 1) if len(df) > 0 else 0
                kpis.append({'label': 'Present Shift Ratio', 'value': f"{pres_rate}%", 'subtext': f"{pres_cnt} present occurrences", 'icon': 'fa-solid fa-calendar-check'})

        # Fallback / General KPIs if empty
        if not kpis:
            kpis.append({'label': 'Total Records', 'value': f"{len(df):,}", 'subtext': 'Rows in dataset', 'icon': 'fa-solid fa-list-ol'})
            kpis.append({'label': 'Attributes', 'value': f"{len(df.columns)}", 'subtext': 'Columns parsed', 'icon': 'fa-solid fa-columns'})
            num_count = sum(1 for c in df.columns if pd.api.types.is_numeric_dtype(df[c]))
            kpis.append({'label': 'Numeric Attributes', 'value': f"{num_count}", 'subtext': 'Metrics available for stats', 'icon': 'fa-solid fa-hashtag'})

        return kpis
