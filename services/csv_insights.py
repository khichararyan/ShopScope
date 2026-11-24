"""
ShopScope Automated Data Insights Engine
Generates human-readable, executive business insights, key drivers,
statistical anomalies, concentration risks, and correlation highlights
from parsed tabular datasets.
"""
import pandas as pd
from services.csv_analyzer import CSVAnalyzer

class CSVInsights:
    """
    Automated textual insights generator for tabular datasets.
    """

    @classmethod
    def generate_insights(cls, df, domain_info, profile=None):
        """
        Synthesizes statistical properties, correlations, and distributions
        into structured executive summary bullets.
        """
        insights = []
        domain_name = domain_info.get('domain', 'General') if isinstance(domain_info, dict) else str(domain_info)
        
        # 1. Dataset Scale & Data Health Insight
        total_rows = len(df)
        total_cols = len(df.columns)
        health_score = profile.get('health_score', 100.0) if profile else 100.0
        
        if health_score >= 90:
            health_note = "High data integrity with minimal missing values or duplicates."
            badge = "success"
        elif health_score >= 70:
            health_note = "Acceptable data quality, but some missing fields or minor duplicates were detected."
            badge = "warning"
        else:
            health_note = "Noticeable data hygiene issues including missing values or duplicate records."
            badge = "danger"

        insights.append({
            'type': 'Data Health & Scope',
            'badge': badge,
            'icon': 'fa-solid fa-shield-halved',
            'title': f"Dataset Overview: {total_rows:,} records across {total_cols} attributes",
            'text': f"The dataset was classified as <strong>{domain_name}</strong> with a data health audit score of <strong>{health_score}%</strong>. {health_note}"
        })

        # 2. Outlier / Anomaly Detection Insight
        num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        for col in num_cols[:4]:
            stats = CSVAnalyzer.get_numerical_statistics(df, col)
            if stats and stats['outlier_count'] > 0:
                insights.append({
                    'type': 'Statistical Anomaly',
                    'badge': 'warning',
                    'icon': 'fa-solid fa-triangle-exclamation',
                    'title': f"Outliers Detected in {col}: {stats['outlier_count']} records ({stats['outlier_percentage']}%)",
                    'text': f"Statistical IQR analysis identified <strong>{stats['outlier_count']} outlier values</strong> outside the expected range [{stats['lower_bound']:,.2f} to {stats['upper_bound']:,.2f}]. Extreme values may influence the average ({stats['mean']:,.2f}) vs median ({stats['median']:,.2f})."
                })
                break  # Show one primary outlier highlight

        # 3. Categorical Concentration / Key Driver Insight
        cat_cols = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
        # Find best categorical column with 2-10 categories
        best_cat = None
        for col in cat_cols:
            n_unq = df[col].nunique()
            if 2 <= n_unq <= 10:
                best_cat = col
                break

        # Check if there is a primary numerical metric to aggregate against
        val_metric = None
        for candidate in ['Revenue', 'revenue', 'Sales', 'sales', 'Amount', 'amount', 'Monthly_Salary', 'Total_Hours', 'Math_Score']:
            if candidate in df.columns:
                val_metric = candidate
                break
        if not val_metric and num_cols:
            val_metric = num_cols[0]

        if best_cat and val_metric:
            try:
                agg = CSVAnalyzer.calculate_group_aggregation(df, best_cat, val_metric, 'sum')
                if agg['results']:
                    top_group = agg['results'][0]
                    if top_group.get('percentage') and top_group['percentage'] >= 25.0:
                        insights.append({
                            'type': 'Concentration Driver',
                            'badge': 'primary',
                            'icon': 'fa-solid fa-bullseye',
                            'title': f"Primary Driver: {top_group['category']} accounts for {top_group['percentage']}% of total {val_metric}",
                            'text': f"Aggregate analysis shows that <strong>{top_group['category']}</strong> is the leading category with a cumulative value of <strong>{top_group['value']:,.2f}</strong>, creating high performance concentration in this segment."
                        })
            except Exception:
                pass

        # 4. Correlation / Relationship Insight
        try:
            corr_data = CSVAnalyzer.calculate_correlation_matrix(df)
            top_corrs = corr_data.get('top_correlations', [])
            if top_corrs:
                strongest = top_corrs[0]
                if strongest['abs_correlation'] >= 0.4:
                    direction = "positive" if strongest['correlation'] > 0 else "inverse"
                    insights.append({
                        'type': 'Correlation Finding',
                        'badge': 'info',
                        'icon': 'fa-solid fa-link',
                        'title': f"{strongest['relationship']} Correlation: {strongest['col1']} & {strongest['col2']} (r = {strongest['correlation']})",
                        'text': f"A statistically notable <strong>{direction} relationship</strong> exists between <strong>{strongest['col1']}</strong> and <strong>{strongest['col2']}</strong>. Increases in {strongest['col1']} consistently correspond to {'higher' if direction == 'positive' else 'lower'} values in {strongest['col2']}."
                    })
        except Exception:
            pass

        # 5. Domain-Specific Strategic Recommendation
        if 'Sales' in domain_name:
            insights.append({
                'type': 'Actionable Recommendation',
                'badge': 'success',
                'icon': 'fa-solid fa-lightbulb',
                'title': "Strategic Focus: Maximize high-margin categories and retain top regional customers",
                'text': "Identify customer segments purchasing premium electronics or high-margin items. Implement targeted loyalty promotions to elevate average order values in lower-performing regions."
            })
        elif 'Student' in domain_name:
            insights.append({
                'type': 'Actionable Recommendation',
                'badge': 'success',
                'icon': 'fa-solid fa-lightbulb',
                'title': "Academic Intervention: Target attendance improvement to bolster core test scores",
                'text': "High attendance correlates directly with upper-quartile scores. Establish early notification mechanisms for students dropping below 80% attendance before examinations."
            })
        elif 'Employee' in domain_name:
            insights.append({
                'type': 'Actionable Recommendation',
                'badge': 'success',
                'icon': 'fa-solid fa-lightbulb',
                'title': "HR Retention: Address workload imbalances and overtime in high-risk departments",
                'text': "Examine satisfaction ratings among staff working frequent overtime. Align compensation with industry tenure benchmarks to mitigate voluntary departures."
            })
        elif 'Financial' in domain_name:
            insights.append({
                'type': 'Actionable Recommendation',
                'badge': 'success',
                'icon': 'fa-solid fa-lightbulb',
                'title': "Cash Management: Monitor recurring debits and maintain liquidity buffer",
                'text': "Track debit spikes to avoid short-term liquidity contractions. Ensure automated transfers are scheduled after peak inflow cycles."
            })
        else:
            insights.append({
                'type': 'Actionable Recommendation',
                'badge': 'success',
                'icon': 'fa-solid fa-lightbulb',
                'title': "Exploratory Next Steps: Segment data by categorical variables",
                'text': "Utilize the interactive Group-by Aggregator and Chart Visualizer to cross-tabulate distributions across specific subsets."
            })

        return insights
