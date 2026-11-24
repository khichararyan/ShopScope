# ShopScope – Smart Data & E-Commerce Analytics Platform

**ShopScope** is a modern, full-stack intelligence and e-commerce analytics web platform. It pairs a comprehensive **Smart CSV Dataset Analytics Engine** (data profiling, automated statistics, IQR outlier diagnostics, interactive Chart.js visualizations, date range comparisons, and publication-ready PDF exports) with a **3NF Relational DBMS E-Commerce Core** (live Fake Store API ingestion, automated price-tracking triggers, shopping cart transactions, analytics views, and dual USD/INR currency conversion).

---

## 🌟 Key Platform Capabilities

### 1. 📊 Smart CSV Dataset Analytics & Intelligence Engine
- **Universal CSV Ingestion:** Drag-and-drop or browse structured datasets up to 16 MB. Supports commas, semicolons, tabs, and pipes (`,\t;|`) with automatic multi-encoding sniffing (`utf-8`, `utf-8-sig`, `latin-1`, `cp1252`).
- **Automatic Schema & Type Classification:** Intelligently tags attributes as **Numerical**, **Categorical**, **Datetime**, or **Identifier**.
- **Data Health Score Audit:** Evaluates dataset hygiene on a 0–100% scale based on missing cell ratios, duplicate rows, and empty columns.
- **Domain Heuristic Detection:** Classifies datasets into specialized domains (*Sales & E-Commerce*, *Student Performance*, *Employee HR*, *Financial Transactions*, *Attendance Records*, or *General Tabular*) with tailored KPI calculations.
- **Advanced Statistical Engine:** Calculates Mean, Median, Mode, Standard Deviation, Variance, Min, Max, Range, Q1, Q3, and Skewness.
- **IQR Outlier Diagnostics:** Identifies anomalies exceeding Tukey's fences ($[Q1 - 1.5\text{IQR}, Q3 + 1.5\text{IQR}]$) with count, percentage, and sample values.
- **Pairwise Correlation Matrix:** Pearson correlation across all numerical attributes, ranking strongest direct and inverse relationships.
- **Interactive Chart.js Visualizer:** Dynamically plots Bar Charts, Line Charts (Trends), Doughnut Charts, and Scatter Plots with one-click PNG export.
- **Automated Executive Findings:** Generates natural language executive summaries, key driver concentrations, and domain-specific strategic recommendations.
- **Tabular Data Explorer & Date Comparison:** Case-insensitive search, column sorting, pagination, and Period 1 vs Period 2 percentage growth/decline comparisons.
- **Executive PDF & CSV Reports:** Builds professional, multi-section executive reports using ReportLab alongside raw statistical CSV summaries.
- **Audit History in MySQL:** Persists analysis metadata, row/column dimensions, and timestamps in the `analysis_history` table.

### 2. 🇮🇳 Indian Rupee (₹) Live Currency Synchronization
- **Live Exchange Rate Engine:** Real-time exchange rate sync via `open.er-api.com/v6/latest/USD` with MySQL caching in `currency_cache` and offline fallback.
- **Indian Numbering System Formatting:** Formats currency according to standard Indian grouping: `₹1,25,000.00` and `₹1,00,00,000.00`.
- **Dual Price Transparency:** Displays converted prices in `₹` while preserving and surfacing authentic source USD prices (`Source: $XX.XX`).

### 3. 🎨 Modern SaaS Interface & Dark Mode
- **Clean Aesthetic:** Elevated SaaS design with card elevations, responsive layouts, subtle shadows, and modern typography.
- **Theme Switcher:** Instant Light / Dark mode toggle with `localStorage` persistence and cross-component reactivity.
- **Pre-Built Sample Datasets:** 5 realistic business datasets in `static/samples/` available for instant one-click analysis.

### 4. 🗄️ Relational DBMS & E-Commerce Core
- **3NF Relational Schema:** 9 tables (`categories`, `products`, `price_history`, `customers`, `orders`, `order_items`, `cart_items`, `currency_cache`, `analysis_history`).
- **Active MySQL Triggers:**
  - `trg_after_product_price_update`: Automatic price audit log distinguishing API vs manual simulation.
  - `trg_after_order_item_insert`: Automatic stock decrement on checkout.
  - `trg_after_order_cancel_restore_stock`: Automatic stock restoration on cancellation.
- **Analytical Views:** `vw_category_sales`, `vw_monthly_order_trends`, `vw_product_analytics`.
- **Atomic Transactions:** Session-authenticated cart management and ACID checkout procedure.

---

## 🛠️ Technology Stack
- **Backend:** Python 3.13, Flask 3.1 (Blueprints Architecture)
- **Data Science & Analytics:** Pandas 3.1, NumPy 2.5, Python-dateutil
- **Document & PDF Reporting:** ReportLab 5.1, Pillow 13.0
- **Database:** MySQL 8.0 / 26.x (InnoDB Engine, Connection Pooling)
- **Frontend:** HTML5, Modern CSS3 (Grid & Flexbox), Vanilla JavaScript (ES6+), Chart.js
- **Security:** Werkzeug Password Hashing (`scrypt`), Session Authentication, Parameterized SQL queries

---

## 🚀 Setup & Execution Guide

### 1. Environment Activation & Dependencies
```bash
# Activate existing virtual environment
source venv/bin/activate

# Verify dependencies
pip install -r requirements.txt
```

### 2. Database Migration
Ensure your MySQL server is running, then run the platform upgrade migration:
```bash
python database/migration_upgrade.py
```

### 3. Run Test Suite
ShopScope includes 87 automated unit and integration tests covering all features:
```bash
python -m unittest discover -s tests -p "test_*.py"
```

### 4. Launch Application
```bash
python app.py
```
*Note: If macOS AirPlay occupies port 5000, ShopScope automatically binds to port **5001** (`http://127.0.0.1:5001`).*

---

## 📁 Directory Structure
```
ShopScope/
├── app.py                         # Application factory, Jinja filters & port finder
├── config.py                      # Environment configuration & upload settings
├── requirements.txt               # Pinned Python package dependencies
├── database/
│   ├── db.py                      # MySQL connection pool & context managers
│   ├── schema.sql                 # Core e-commerce tables, triggers & views
│   └── migration_upgrade.py       # Platform upgrade migration (currency_cache, analysis_history)
├── services/
│   ├── csv_detector.py            # Encoding, delimiter sniffing, schema & health scoring
│   ├── csv_analyzer.py            # Descriptive stats, IQR outliers, group-by, correlations
│   ├── csv_insights.py            # Automated executive findings & anomaly synthesis
│   ├── csv_explorer.py            # Search, filter, paginate & date range comparison
│   ├── pdf_generator.py           # ReportLab executive PDF report builder
│   └── currency_service.py        # Live USD-INR exchange sync & Indian formatting
├── routes/
│   ├── csv_routes.py              # CSV upload, studio, APIs, explorer, reports & history
│   ├── main_routes.py             # SaaS homepage & about page
│   ├── product_routes.py          # Product explorer, catalog search, filters & price history
│   ├── compare_routes.py          # Side-by-side product comparison matrix
│   ├── cart_routes.py             # Shopping cart & session items
│   ├── order_routes.py            # Checkout transaction, order history & invoices
│   ├── auth_routes.py             # Customer registration, login & profile
│   ├── admin_routes.py            # Admin operations & Fake Store API synchronization
│   └── analytics_routes.py        # E-commerce store metrics & Chart.js views
├── static/
│   ├── css/style.css              # SaaS design system, dark mode & components
│   ├── js/
│   │   ├── csv_analytics.js       # Drag-and-drop file upload & profiling UI
│   │   ├── csv_analysis_studio.js # Interactive Chart.js visualizer & stats controls
│   │   ├── theme.js               # Light/Dark mode manager
│   │   ├── products.js            # Product explorer search & filter engine
│   │   └── compare.js             # Comparison matrix controller
│   └── samples/                   # 5 pre-built sample CSV datasets
├── templates/
│   ├── base.html                  # SaaS navbar, live currency ticker, footer & theme toggle
│   ├── index.html                 # Modern SaaS landing page
│   ├── csv/
│   │   ├── upload.html            # Drag-and-drop upload zone & sample cards
│   │   ├── analyze.html           # Interactive analysis studio, charts & stats
│   │   ├── explorer.html          # Tabular data explorer & date comparison
│   │   └── history.html           # Audit log of past dataset analyses
│   └── ...                        # Product, cart, order, compare, admin & auth templates
├── docs/                          # Comprehensive technical & DBMS documentation
└── tests/                         # 87 automated unit & integration tests
```

---

## 🔒 Security & Quality Standards
- **Input Sanitization:** Parameterized SQL queries (`%s`) across all database operations.
- **Path Traversal Protection:** Validated through `werkzeug.utils.secure_filename` and strict whitelist checks for sample downloads.
- **File Validation:** MIME and extension validation enforcing `.csv` format and a 16 MB upload limit.
- **Session Isolation:** Uploaded datasets assigned unique UUIDs and isolated per user session.
- **Password Security:** Scrypt password hashing via `werkzeug.security`.
