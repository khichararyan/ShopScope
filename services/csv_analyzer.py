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

    @classmethod
    def get_numerical_statistics(cls, df, column_name):
        """
        Calculates detailed descriptive statistics and IQR outliers for a numerical column.
        """
        if column_name not in df.columns:
            raise ValueError(f"Column '{column_name}' not found in dataset.")

        raw_series = df[column_name]
        if pd.api.types.is_numeric_dtype(raw_series):
            series = raw_series.dropna()
        else:
            cleaned = raw_series.dropna().astype(str).str.strip().str.replace(r'[$€£¥₹,% ]', '', regex=True)
            cleaned = cleaned.str.replace(r'^(?:Rs\.?|INR|USD|EUR|GBP)\s*', '', regex=True, case=False)
            cleaned = cleaned.str.replace(r'^\((.*)\)$', r'-\1', regex=True)
            series = pd.to_numeric(cleaned, errors='coerce').dropna()

        n = len(series)
        if n == 0:
            return None

        mean_val = float(series.mean())
        median_val = float(series.median())
        min_val = float(series.min())
        max_val = float(series.max())
        val_range = float(max_val - min_val)
        sum_val = float(series.sum())

        std_val = float(series.std(ddof=1)) if n > 1 else 0.0
        var_val = float(series.var(ddof=1)) if n > 1 else 0.0

        # Mode
        mode_series = series.mode()
        mode_val = float(mode_series.iloc[0]) if not mode_series.empty else median_val

        # Quartiles
        q1 = float(series.quantile(0.25))
        q2 = float(series.quantile(0.50))
        q3 = float(series.quantile(0.75))
        iqr = float(q3 - q1)

        # IQR Outliers
        lower_bound = q1 - (1.5 * iqr)
        upper_bound = q3 + (1.5 * iqr)
        outliers_series = series[(series < lower_bound) | (series > upper_bound)]
        outlier_count = int(len(outliers_series))
        outlier_pct = round((outlier_count / n) * 100, 2) if n > 0 else 0.0

        # Skewness
        skewness = float(series.skew()) if n > 2 else 0.0
        if math.isnan(skewness):
            skewness = 0.0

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
            'outlier_values': [round(x, 2) for x in outliers_series.head(10).tolist()],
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
    def calculate_correlation_matrix(cls, df):
        """
        Computes Pearson correlation coefficient between all numerical attributes.
        """
        num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        # Convert any potential string numbers
        clean_num_df = pd.DataFrame()
        for col in df.columns:
            raw_c = df[col]
            if pd.api.types.is_numeric_dtype(raw_c):
                converted = pd.to_numeric(raw_c, errors='coerce')
            else:
                cleaned = raw_c.dropna().astype(str).str.strip().str.replace(r'[$€£¥₹,% ]', '', regex=True)
                cleaned = cleaned.str.replace(r'^(?:Rs\.?|INR|USD|EUR|GBP)\s*', '', regex=True, case=False)
                cleaned = cleaned.str.replace(r'^\((.*)\)$', r'-\1', regex=True)
                converted = pd.to_numeric(cleaned, errors='coerce')

            if converted.notna().sum() > (len(df) * 0.5) and converted.nunique() > 1:
                clean_num_df[col] = converted

        if clean_num_df.shape[1] < 2:
            return {'columns': [], 'matrix': [], 'top_correlations': []}

        corr = clean_num_df.corr(method='pearson').fillna(0)
        cols = list(corr.columns)

        # Build 2D matrix
        matrix = []
        for row_col in cols:
            row_vals = []
            for col_col in cols:
                row_vals.append(round(float(corr.loc[row_col, col_col]), 3))
            matrix.append(row_vals)

        # Identify top positive and negative correlations (excluding diagonal 1.0)
        pairs = []
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                c1 = cols[i]
                c2 = cols[j]
                val = float(corr.loc[c1, c2])
                if not math.isnan(val):
                    pairs.append({
                        'col1': c1,
                        'col2': c2,
                        'correlation': round(val, 3),
                        'abs_correlation': abs(val),
                        'relationship': 'Strong Positive' if val >= 0.7 else ('Moderate Positive' if val >= 0.3 else ('Strong Negative' if val <= -0.7 else ('Moderate Negative' if val <= -0.3 else 'Weak / None')))
                    })

        pairs.sort(key=lambda x: x['abs_correlation'], reverse=True)

        return {
            'columns': cols,
            'matrix': matrix,
            'top_correlations': pairs[:8]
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
