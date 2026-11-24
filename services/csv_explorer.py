"""
ShopScope Data Explorer & Date Range Comparison Engine
Provides server-side and client-side searching, sorting, pagination,
column filtering, and comparative date-range growth/decline analysis.
"""
import pandas as pd
import numpy as np
from datetime import datetime

class CSVExplorer:
    """
    Search, filter, paginate, and compare time periods across tabular datasets.
    """

    @classmethod
    def query_dataset(cls, df, search_term='', sort_column=None, sort_direction='asc', page=1, page_size=20, column_filters=None):
        """
        Filters, sorts, and paginates a DataFrame.
        """
        filtered_df = df.copy()

        # 1. Global search term across all columns
        if search_term and search_term.strip():
            term = str(search_term).strip().lower()
            mask = filtered_df.astype(str).apply(lambda row: row.str.lower().str.contains(term, regex=False).any(), axis=1)
            filtered_df = filtered_df[mask]

        # 2. Column-specific filters
        if column_filters and isinstance(column_filters, dict):
            for col, val in column_filters.items():
                if col in filtered_df.columns and val is not None and str(val).strip():
                    filtered_df = filtered_df[filtered_df[col].astype(str).str.lower() == str(val).lower()]

        total_filtered_rows = len(filtered_df)

        # 3. Sorting
        if sort_column and sort_column in filtered_df.columns:
            ascending = (sort_direction.lower() == 'asc')
            # Check if numeric
            if pd.api.types.is_numeric_dtype(filtered_df[sort_column]):
                filtered_df = filtered_df.sort_values(by=sort_column, ascending=ascending)
            else:
                filtered_df = filtered_df.sort_values(by=sort_column, ascending=ascending, key=lambda x: x.astype(str).str.lower())

        # 4. Pagination
        total_pages = max(1, (total_filtered_rows + page_size - 1) // page_size)
        page = max(1, min(page, total_pages))
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size

        paginated_df = filtered_df.iloc[start_idx:end_idx].copy()

        # Clean NaN/null values for JSON serialization
        records = []
        for _, row in paginated_df.iterrows():
            clean_row = {}
            for k, v in row.items():
                if pd.isna(v) or v is None:
                    clean_row[k] = "-"
                elif isinstance(v, float):
                    clean_row[k] = round(v, 2)
                else:
                    clean_row[k] = str(v)
            records.append(clean_row)

        return {
            'total_rows': total_filtered_rows,
            'page': page,
            'page_size': page_size,
            'total_pages': total_pages,
            'rows': records
        }

    @classmethod
    def compare_date_ranges(cls, df, date_col, metric_col, p1_start, p1_end, p2_start, p2_end, agg_func='sum'):
        """
        Compares a numerical metric across two distinct date periods (Period 1 vs Period 2).
        Calculates absolute change and percentage growth/decline.
        """
        if date_col not in df.columns or metric_col not in df.columns:
            raise ValueError(f"Specified date column '{date_col}' or metric '{metric_col}' not found.")

        # Ensure datetime
        work_df = df.copy()
        work_df[date_col] = pd.to_datetime(work_df[date_col], errors='coerce')
        work_df[metric_col] = pd.to_numeric(work_df[metric_col], errors='coerce')
        work_df = work_df.dropna(subset=[date_col, metric_col])

        # Parse comparison periods
        d_p1_start = pd.to_datetime(p1_start)
        d_p1_end = pd.to_datetime(p1_end)
        d_p2_start = pd.to_datetime(p2_start)
        d_p2_end = pd.to_datetime(p2_end)

        df_p1 = work_df[(work_df[date_col] >= d_p1_start) & (work_df[date_col] <= d_p1_end)]
        df_p2 = work_df[(work_df[date_col] >= d_p2_start) & (work_df[date_col] <= d_p2_end)]

        agg_func = agg_func.lower()
        if agg_func == 'mean':
            val1 = float(df_p1[metric_col].mean()) if len(df_p1) > 0 else 0.0
            val2 = float(df_p2[metric_col].mean()) if len(df_p2) > 0 else 0.0
        elif agg_func == 'count':
            val1 = float(len(df_p1))
            val2 = float(len(df_p2))
        else: # sum
            val1 = float(df_p1[metric_col].sum()) if len(df_p1) > 0 else 0.0
            val2 = float(df_p2[metric_col].sum()) if len(df_p2) > 0 else 0.0

        val1 = round(val1, 2)
        val2 = round(val2, 2)
        abs_diff = round(val2 - val1, 2)
        pct_change = round(((val2 - val1) / val1 * 100), 2) if val1 > 0 else (0.0 if val2 == 0 else 100.0)

        direction = "Growth" if abs_diff > 0 else ("Decline" if abs_diff < 0 else "Neutral")

        return {
            'date_column': date_col,
            'metric_column': metric_col,
            'aggregation_function': agg_func,
            'period1': {
                'start': str(p1_start),
                'end': str(p1_end),
                'record_count': len(df_p1),
                'value': val1
            },
            'period2': {
                'start': str(p2_start),
                'end': str(p2_end),
                'record_count': len(df_p2),
                'value': val2
            },
            'comparison': {
                'absolute_change': abs_diff,
                'percentage_change': pct_change,
                'direction': direction,
                'summary': f"Metric changed by {abs_diff:+,.2f} ({pct_change:+,.1f}%) from Period 1 to Period 2."
            }
        }
