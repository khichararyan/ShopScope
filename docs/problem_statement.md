# ShopScope: Problem Statement & Objectives
## College DBMS Micro-Project Academic Specification

---

## 1. Problem Statement

In contemporary digital commerce, consumers face two persistent challenges:
1. **Catalog Information Fragmentation:** Potential buyers often navigate across disconnected web interfaces without an intuitive mechanism to compare specifications, ratings, and price points side-by-side.
2. **Opaque Dynamic Pricing:** Modern e-commerce platforms frequently adjust product prices dynamically according to demand, seasonal promotions, or algorithmic re-pricing. Without persistent historical price auditing, consumers cannot discern whether a stated discount represents an authentic all-time price drop or an inflated baseline markup.

From an academic Database Management System (DBMS) standpoint, typical student projects often implement rudimentary, disconnected Create-Read-Update-Delete (CRUD) applications. Such systems typically suffer from:
- Lack of normalization (storing flat, redundant strings leading to insertion, update, and deletion anomalies).
- Complete absence of database-level automation (relying entirely on brittle application code rather than database **triggers** and **stored procedures**).
- Failure to enforce referential integrity and atomicity across multi-item transactions.
- Disregard for pre-computed analytical **views** to power business intelligence visualizations.

**ShopScope** directly resolves these challenges by architecting an end-to-end, full-stack e-commerce catalog exploration, multi-product comparison, and time-series price analytics system powered by an industrial-grade MySQL relational database engine.

---

## 2. Project Objectives

### Primary DBMS & Architectural Objectives
1. **Third Normal Form (3NF) Relational Architecture:**
   Design and implement a relational database schema structured into 7 core tables (`categories`, `products`, `price_history`, `customers`, `orders`, `order_items`, `cart_items`) that eliminates update anomalies and guarantees referential integrity through foreign key cascades and domain constraints.
2. **Automated Database Triggers:**
   Deploy database-level triggers to enforce business governance independently of application-tier logic:
   - `trg_after_product_price_update`: Automatically captures every price modification and records an immutable historical audit row into `price_history`.
   - `trg_after_order_item_insert`: Automatically deducts product stock upon line-item insertion.
   - `trg_after_order_cancel_restore_stock`: Automatically restores stock if an order status transitions to `CANCELLED`.
3. **Transaction Management & ACID Compliance:**
   Guarantee transaction atomicity during order checkout using `START TRANSACTION`, `COMMIT`, and `ROLLBACK` blocks, preventing partial order creation or orphan order item entries.
4. **Analytical SQL Views:**
   Create pre-aggregated database views (`vw_category_sales`, `vw_monthly_order_trends`, `vw_product_analytics`) to power real-time Chart.js business intelligence dashboards.
5. **Real-World API Ingestion Pipeline:**
   Build an automated Python `requests` ETL pipeline to ingest live product feeds from the **Fake Store API** (`https://fakestoreapi.com/products`), normalizing unstructured data into relational tables.
6. **Consumer-Centric E-Commerce Features:**
   Provide responsive product exploration, multi-criteria filtering (category, price slider, star rating), side-by-side comparison with lowest-price highlighting, interactive Chart.js price trend visualizers, and an administrative control panel.

---

## 3. Scope & Academic Evaluation Boundaries

- **In Scope:**
  - Full relational schema design, DDL script authoring, and index optimization.
  - Ingestion and synchronization from external REST APIs into MySQL.
  - Time-series price audit tracking via triggers.
  - Multi-product comparison matrix highlighting the lowest-priced item.
  - Secure customer registration, session authentication, and `scrypt` password hashing.
  - Shopping cart management and transactional checkout.
  - Printable simulated invoice generation with cross-customer privacy enforcement.
  - Interactive Chart.js analytics dashboard (Revenue curves, Category distribution, Top products, Price distribution, Order statuses).
  - Admin management suite with catalog CRUD, order status progression, and API synchronization.

- **Out of Scope / Limitations:**
  - Real-world monetary payment processing (all checkouts are simulated demonstrations).
  - Multi-warehouse logistics or external courier shipment APIs.
  - Distributed multi-region database sharding (tailored for single-node MySQL college evaluation).
