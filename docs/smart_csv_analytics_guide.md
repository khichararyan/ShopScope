# ShopScope Smart CSV Analytics & Intelligence Engine – Technical Documentation

## 1. Overview
The **ShopScope Smart CSV Analytics** system transforms raw, arbitrary structured CSV datasets into actionable business intelligence, statistical diagnostics, and interactive visual dashboards.

Users can upload any structured CSV file (up to 16 MB) or select from 5 pre-built domain templates (Sales, Academic, HR, Finance, Attendance). The engine automatically classifies column data types, computes a comprehensive data health score, identifies domain categories, calculates descriptive and distribution metrics, flags statistical IQR outliers, detects pairwise correlations, and renders interactive Chart.js visualizations alongside executive PDF reports.

---

## 2. Architecture & Pipeline

```mermaid
flowchart TD
    A["CSV Dataset (User Upload or Sample)"] --> B["services/csv_detector.py"]
    B --> B1["Encoding & Delimiter Sniffing"]
    B --> B2["Semantic Column Classification (Numeric, Cat, Date, ID)"]
    B --> B3["Data Health Score Audit (0-100%)"]
    B --> B4["Domain Heuristic Detection"]
    
    B --> C["Session Ingestion & Storage"]
    C --> D["services/csv_analyzer.py"]
    C --> E["services/csv_insights.py"]
    C --> F["services/csv_explorer.py"]
    
    D --> D1["Descriptive Stats (Mean, Median, Std, IQR)"]
    D --> D2["Outlier Detection (Tukey IQR Boundaries)"]
    D --> D3["Correlation Matrix (Pearson)"]
    D --> D4["Group-by Aggregations"]
    D --> D5["Domain KPIs"]
    
    E --> E1["Automated Natural Language Findings"]
    
    F --> F1["Tabular Data Explorer (Search, Sort, Paginate)"]
    F --> F2["Date Range Comparison Engine"]
    
    D --> G["services/pdf_generator.py (ReportLab)"]
    E --> G
    G --> H["Executive PDF Report Export"]
    
    D --> I["Interactive Visualizer (Chart.js Bar/Line/Donut/Scatter)"]
    
    D --> J["MySQL Database: analysis_history"]
```

---

## 3. Core Modules & Algorithms

### 3.1 Dataset Ingestion & Profiling (`services/csv_detector.py`)
- **Encoding Sniffing:** Iteratively tests `utf-8`, `utf-8-sig`, `latin-1`, `cp1252` to guarantee zero unicode crash on arbitrary text encodings.
- **Delimiter Sniffing:** Employs Python's `csv.Sniffer` across commas, semicolons, tabs, and pipes (`,\t;|`).
- **Semantic Column Classification:**
  - `numerical`: Int/Float types representing continuous or discrete measurements.
  - `categorical`: String/Object types with low-to-moderate unique cardinality ($\le 40$ unique values or $< 40\%$ unique ratio).
  - `datetime`: Strings matching timestamp patterns validated via sample parsing.
  - `identifier`: Columns ending with `_id`, `id`, `uuid`, or having $100\%$ unique alphanumeric values.
- **Data Health Score (0–100%):**
  $$\text{Health Score} = 100 - (\text{Missing Ratio} \times 40) - (\text{Duplicate Ratio} \times 30) - (\text{Empty Cols} \times 10)$$
  Scores $\ge 90\%$ receive a Green badge; $70-89\%$ receive Yellow; $< 70\%$ receive Red.

### 3.2 Statistical Computation & IQR Outliers (`services/csv_analyzer.py`)
- **Descriptive Statistics:** Computes Mean, Median, Mode, Standard Deviation, Variance, Min, Max, Range, Q1 (25th percentile), Q3 (75th percentile), IQR, and Skewness.
- **IQR Outlier Detection (Tukey's Fences):**
  $$\text{Lower Bound} = Q1 - (1.5 \times \text{IQR})$$
  $$\text{Upper Bound} = Q3 + (1.5 \times \text{IQR})$$
  Values strictly outside $[\text{Lower Bound}, \text{Upper Bound}]$ are flagged as statistical anomalies, reporting count, percentage, and sample outlier values.
- **Pearson Pairwise Correlation:**
  $$r_{xy} = \frac{\sum (x_i - \bar{x})(y_i - \bar{y})}{\sqrt{\sum (x_i - \bar{x})^2 \sum (y_i - \bar{y})^2}}$$
  Ranks strongest direct ($r \ge +0.4$) and inverse ($r \le -0.4$) relationships.

### 3.3 Automated Executive Findings (`services/csv_insights.py`)
Generates actionable, human-readable insights:
- **Data Scale & Health:** Summary of rows, columns, and data hygiene.
- **Statistical Anomalies:** Highlights presence and impact of outlier values on means vs medians.
- **Concentration Drivers:** Identifies if a single category controls $\ge 25\%$ of aggregate metric volume.
- **Correlation Findings:** Interprets strong pairwise numeric trends.
- **Strategic Recommendations:** Actionable operational next steps tailored to the classified domain.

### 3.4 Data Explorer & Date Range Comparison (`services/csv_explorer.py`)
- **Interactive Explorer:** Case-insensitive substring search across all columns, ascending/descending numeric and textual sorting, and server-side pagination.
- **Date Range Comparison:** Computes metric values for Period 1 ($[t_{1a}, t_{1b}]$) vs Period 2 ($[t_{2a}, t_{2b}]$), evaluating:
  $$\text{Absolute Change} = V_2 - V_1$$
  $$\text{Percentage Change} = \left(\frac{V_2 - V_1}{V_1}\right) \times 100$$
  Classifies direction as Growth, Decline, or Neutral.

### 3.5 Executive PDF Generator (`services/pdf_generator.py`)
Leverages ReportLab to synthesize an executive document containing:
- Formal header banner with generation timestamp
- Dataset overview and health score table
- Domain KPIs grid
- Executive data insights and recommendations
- Full descriptive statistics and outlier matrix
- Confidentiality footer

### 3.6 MySQL Audit Persistence (`analysis_history`)
Every uploaded dataset and generated analysis is recorded into the `analysis_history` table in MySQL with row counts, column counts, detected domain, file size, timestamp, and customer attribution (if authenticated).

---

## 4. Pre-Built Sample Datasets (`static/samples/`)
1. **`sales_data.csv` (80 rows):** Multi-region e-commerce orders with units sold, unit prices, revenues, margins, and payment modes.
2. **`student_performance.csv` (60 rows):** Student academic metrics tracking attendance, study hours, Math/Science/English scores, and grades.
3. **`employee_attrition.csv` (64 rows):** HR organizational dataset tracking departments, salaries, tenure, satisfaction ratings, overtime, and turnover.
4. **`finance_transactions.csv` (74 rows):** Cash-flow ledger recording accounts, credit/debit transaction types, amounts, and running balances.
5. **`attendance_records.csv` (140 rows):** Shift logs tracking check-in/out timestamps, hours worked, and presence/leave statuses.
