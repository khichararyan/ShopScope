# ShopScope: Complete System & Application Workflow
## College DBMS Micro-Project Operational Architecture

---

## 1. System Architectural Overview

**ShopScope** is structured as a modular, three-tier full-stack application:
- **Presentation Tier:** Semantic HTML5, responsive CSS3 styling, vanilla JavaScript, and Chart.js 4.4 interactive charts.
- **Application Tier:** Python Flask 3.1 with modular Blueprints (`main`, `products`, `compare`, `auth`, `cart`, `orders`, `analytics`, `admin`), parameterized SQL query execution, and session management.
- **Data Tier:** MySQL Relational Database (InnoDB storage engine) enforcing 3NF normalization, foreign key constraints, analytical views, and event triggers.
- **External Integration Tier:** Python Requests client interfacing with the **Fake Store API** (`https://fakestoreapi.com/products`) for catalog seeding and real-time synchronization.

---

## 2. End-to-End Operational Lifecycle

The operational flow spans 8 interconnected phases:

```
[Fake Store API]
       │ (REST JSON)
       ▼
[database/seed.py] ──> [categories & products tables] ──> [trg_after_product_price_update] ──> [price_history]
                                     │
       ┌─────────────────────────────┼─────────────────────────────┐
       ▼                             ▼                             ▼
[Product Explorer]           [Product Compare]             [Price Visualizer]
(Filter/Search/Sort)         (2-4 Products Matrix)         (Chart.js Time-Series)
       │
       ▼
[Customer Session] ──> [cart_items] ──> [Atomic Checkout Transaction]
                                                 │
                             ┌───────────────────┴───────────────────┐
                             ▼                                       ▼
                       [orders Header]                      [order_items Detail]
                             │                                       │
                             └───────────────┬───────────────────────┘
                                             ▼
                                 [Stock Deduction Trigger]
                                             │
                                             ▼
                        [Analytics Dashboard & Admin Panel]
```

---

## 3. Detailed Workflow Breakdown

### Phase 1: Database Initialization & External Data Ingestion
1. **Environment Bootstrapping:** The application loads database credentials securely from `.env` using `python-dotenv`.
2. **Schema & Trigger Setup:** `database/init_db.py` executes `database/schema.sql` to establish the 7 normalized tables, followed by `database/triggers_and_views.sql` to define triggers, analytical views, and stored procedures.
3. **External API Fetching:**
   - The seeder sends an HTTP GET request to `https://fakestoreapi.com/products`.
   - Categories (`electronics`, `jewelery`, `men's clothing`, `women's clothing`) are extracted and upserted into `categories`.
   - Products are normalized and inserted into `products`.
   - For every inserted product, a baseline price observation record is logged into `price_history` tagged with `'Initial Catalog Listing'`. Duplicate entries are prevented using title matching.

---

### Phase 2: Catalog Exploration & Dynamic Filtering
1. **User Interaction:** The user accesses `/products` and adjusts search parameters:
   - Keyword text search (`q=shirt`).
   - Category filter dropdown (`category=3`).
   - Price range bounds (`min_price=10&max_price=100`).
   - Star rating floor (`rating=4`).
   - Sort criteria (`price_asc`, `price_desc`, `rating_desc`).
2. **Database Querying:**
   - The client issues an asynchronous fetch to `/api/products?...`.
   - The backend constructs a parameterized SQL query matching the criteria.
   - MySQL executes the query using the indexed paths (`idx_products_category`, `idx_products_price`, `idx_products_rating`).
3. **DOM Rendering:** JavaScript dynamically renders responsive product cards showing thumbnails, prices, star badges, and action buttons.

---

### Phase 3: Side-by-Side Product Comparison
1. **Product Selection:** Users select between 2 and 4 products across the catalog using interactive "Compare" checkboxes or query parameters (`/compare?ids=1,2,3`).
2. **Matrix Construction:**
   - The backend executes `SELECT ... FROM products WHERE product_id IN (%s, %s, %s)`.
   - The template formats a side-by-side comparison matrix evaluating:
     - Image & Commercial Title.
     - Category Taxonomy.
     - Current Retail Price.
     - Customer Rating & Review Count.
     - Inventory Availability.
3. **Lowest-Price Highlighting:**
   - Client-side JavaScript identifies the minimum price among compared items and renders a prominent green **"Lowest Price"** badge over the winner.

---

### Phase 4: Time-Series Price History Tracking
1. **Trigger-Driven Price Logging:**
   - Whenever an administrator modifies a product's price, the MySQL trigger `trg_after_product_price_update` fires automatically.
   - It records the previous price, new price, price delta, timestamp (`NOW()`), and change reason into `price_history`.
2. **Chart.js Visualization:**
   - On the product detail page, an AJAX call requests `/api/products/<id>/price-history`.
   - Chart.js renders a smooth, interactive line chart displaying the exact date, time, and price trajectory.
   - Single-observation products display an informative notice: *"Baseline catalog listing recorded. No price fluctuations observed yet."*

---

### Phase 5: Authentication & Customer Session Management
1. **Registration:**
   - New customers register with full name, email, password, phone, and shipping address.
   - Passwords are encrypted using Werkzeug's `generate_password_hash` (`scrypt:32768:8:1`).
2. **Login & Session Creation:**
   - Upon authentication, customer credentials are verified using `check_password_hash`.
   - A cryptographically signed HTTP session cookie is established storing `user_id`, `user_name`, and `user_role`.

---

### Phase 6: Shopping Cart & Atomic Checkout
1. **Cart Operations:**
   - Adding an item inserts a row into `cart_items` or increments `quantity` if the item is already present (via `uq_customer_product`).
2. **Transactional Checkout:**
   - When the customer clicks "Confirm Order", the Flask backend initiates an atomic database transaction:
     ```python
     with get_db_connection() as conn:
         conn.start_transaction()
         # 1. Verify stock availability
         # 2. Insert order header into orders
         # 3. Insert line items into order_items
         # 4. Clear customer cart_items
         conn.commit()
     ```
   - If an error occurs (such as an out-of-stock event or database disconnect), `conn.rollback()` executes, guaranteeing that incomplete orders are never created.
   - Concurrently, the MySQL trigger `trg_after_order_item_insert` automatically decrements the `stock_quantity` of each purchased item.

---

### Phase 7: Order Invoicing & Privacy Protection
1. **Invoice Generation:** The customer receives a printable order confirmation receipt displaying order items, unit price snapshots, and total balance.
2. **Access Control:**
   - Access to `/orders/<order_id>` is strictly verified:
     ```python
     if order['customer_id'] != session['user_id'] and session.get('user_role') != 'admin':
         abort(403)
     ```
   - Unauthorized attempts by one customer to inspect another customer's order receipt trigger an immediate **403 Forbidden** HTTP response.

---

### Phase 8: Business Intelligence Analytics & Admin Operations
1. **Analytics Dashboard:**
   - `/analytics` executes analytical queries and accesses MySQL views (`vw_category_sales`, `vw_monthly_order_trends`, `vw_product_analytics`).
   - Renders 6 summary KPI cards and 5 Chart.js charts (Revenue curve, Category donut, Top products bar, Price distribution, Order status doughnut).
2. **Administrative Control:**
   - Privileged `/admin` routes (protected by `@admin_required`) allow administrators to:
     - Add, edit, and delete catalog products.
     - Adjust product prices (triggering `price_history` updates).
     - Progress order statuses (`PENDING` $\rightarrow$ `SHIPPED` $\rightarrow$ `DELIVERED`).
     - Trigger live synchronization with the external Fake Store API.
