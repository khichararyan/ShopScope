# ShopScope: Smart E-commerce Product & Price Analytics System
## Comprehensive DBMS Micro-Project Final Report

---

**Academic Course:** Database Management Systems (DBMS)  
**Project Title:** ShopScope – Smart E-commerce Product & Price Analytics System  
**Implementation Technology:** Python Flask 3.1, MySQL (InnoDB), HTML5/CSS3/JavaScript, Chart.js 4.4, Requests  
**Submission Scope:** Complete Full-Stack Database Application, Relational DDL, Stored Logic & Academic Documentation  

---

## Executive Summary

**ShopScope** is an end-to-end e-commerce exploration, multi-product comparison, and time-series price analytics web application designed as a college DBMS micro-project. The system bridges the gap between traditional introductory CRUD database projects and production-grade database engineering.

Operating on a strictly normalized Third Normal Form (3NF) relational database running on the MySQL InnoDB engine, ShopScope demonstrates core database management system principles:
1. Automated audit logging via database triggers (`trg_after_product_price_update`).
2. Point-in-time financial truth preservation in line-item junction tables (`order_items`).
3. ACID-compliant checkout transactions with automatic rollback and trigger-driven stock deduction.
4. Business intelligence aggregation using pre-computed database views (`vw_category_sales`, `vw_monthly_order_trends`, `vw_product_analytics`).
5. Live external REST API ingestion and synchronization from the Fake Store API.
6. Role-based access control, cryptographic password hashing (`scrypt`), and parameterized SQL queries preventing SQL injection vulnerabilities.

---

## 1. Introduction

E-commerce platforms generate massive volumes of dynamic structured data: catalog inventories, shifting prices, customer accounts, and sequential order flows. While modern frontends are visually appealing, the architectural integrity of any commercial retail platform depends fundamentally on its underlying database design.

Introductory database courses often suffer from artificial disconnects where students write isolated SQL statements on static sample tables. ShopScope was engineered to unify database theory with real-world software engineering. Every user action in the browser—from searching a catalog to placing an order or reviewing price trends—directly maps to relational algebra operations, transaction management, and automated trigger logic.

---

## 2. Problem Statement & Objectives

### 2.1. Problem Statement
Consumers shopping online struggle with fragmented product specifications and opaque, dynamic pricing algorithms. Without a persistent historical price audit trail, buyers cannot distinguish between genuine discounts and artificially inflated baseline markups.
Furthermore, typical educational database implementations frequently:
- Store unnormalized redundant data leading to insertion, update, and deletion anomalies.
- Rely on brittle application-layer scripts rather than database engine triggers and constraints.
- Fail to maintain historical price accuracy on previously placed orders.

### 2.2. Project Objectives
1. **Normalized Relational Architecture:** Model an e-commerce platform across 7 normalized 3NF tables (`categories`, `products`, `price_history`, `customers`, `orders`, `order_items`, `cart_items`).
2. **Automated Audit Triggers:** Employ database triggers to capture price adjustments and automate inventory movements without application-level intervention.
3. **Transaction Reliability:** Enforce full ACID properties during checkout to prevent partial orders and orphaned line items.
4. **Interactive Analytics:** Expose real-time business metrics through pre-aggregated MySQL views and interactive Chart.js visualizations.
5. **Real-World API Ingestion:** Build an automated ETL pipeline using Python Requests to ingest and normalize external catalog feeds from the Fake Store API.

---

## 3. Existing System vs. Proposed System

| Dimension | Existing / Typical Student Systems | Proposed ShopScope System |
| :--- | :--- | :--- |
| **Database Architecture** | Flat, unnormalized single-table or 1NF schemas with heavy redundancy. | Strict 3NF/BCNF relational architecture with formal referential constraints. |
| **Price Tracking** | Overwrites current price in-place; zero historical memory of prior prices. | Automated trigger logging every price change into an immutable time-series table. |
| **Checkout Integrity** | Multiple loose SQL queries without transaction management; susceptible to partial failures. | Strict atomic transaction blocks (`START TRANSACTION`, `COMMIT`, `ROLLBACK`) with stock verification. |
| **Data Ingestion** | Hardcoded static SQL files or manually typed sample rows. | Automated ETL ingestion pipeline interfacing with external REST APIs with deduplication. |
| **Security** | Plaintext or MD5 passwords; raw string concatenation vulnerable to SQL injection. | Cryptographic `scrypt` hashing, parameterized SQL queries (`%s`), session role protection. |
| **Analytics** | Static HTML tables or manual calculations. | Pre-aggregated SQL views powering 5 interactive Chart.js visualizations. |

---

## 4. Technology Stack & Architectural Justification

```
               ┌────────────────────────────────────────────────────────┐
               │                    PRESENTATION TIER                   │
               │   Semantic HTML5 • CSS3 (Variables, Flex/Grid)         │
               │   Vanilla JavaScript ES6+ • Chart.js 4.4               │
               └───────────────────────────▲────────────────────────────┘
                                           │ HTTP/JSON
               ┌───────────────────────────▼────────────────────────────┐
               │                    APPLICATION TIER                    │
               │   Python 3.13 • Flask 3.1 Framework                    │
               │   Werkzeug Security (scrypt) • Python-dotenv           │
               │   Blueprints: main, products, compare, auth,           │
               │               cart, orders, analytics, admin           │
               └───────────────────────────▲────────────────────────────┘
                                           │ mysql-connector-python (Pooled)
               ┌───────────────────────────▼────────────────────────────┐
               │                       DATA TIER                        │
               │   MySQL 8+ / InnoDB Storage Engine                     │
               │   3NF Relational Tables • Foreign Key Cascades         │
               │   Triggers • Analytical Views • Stored Procedures      │
               └────────────────────────────────────────────────────────┘
```

- **Frontend:** Semantic HTML5, CSS3, vanilla JavaScript, and Chart.js 4.4. No heavyweight single-page application framework (e.g., React/Angular) was introduced, ensuring minimal bundle overhead and direct DOM control.
- **Backend Framework:** Python Flask 3.1. Chosen for its clean routing, lightweight footprint, and direct interface with database connection pools.
- **Database Engine:** MySQL with InnoDB. Selected for native foreign key enforcement, row-level locking, ACID compliance, and robust trigger support.
- **Database Driver:** `mysql-connector-python` with connection pooling (`pool_size=5`), eliminating connection setup latency.
- **Security:** `werkzeug.security` (`scrypt`) for password hashing. Plaintext passwords are never stored or logged.

---

## 5. System Architecture & Conceptual Design

### 5.1. Entity-Relationship (ER) Diagram
The system models 7 core entities with their primary keys, foreign keys, and cardinalities:

```mermaid
erDiagram
    CATEGORIES ||--o{ PRODUCTS : "classifies"
    PRODUCTS ||--o{ PRICE_HISTORY : "tracks"
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--|{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "ordered_in"
    CUSTOMERS ||--o{ CART_ITEMS : "holds"
    PRODUCTS ||--o{ CART_ITEMS : "stored_in"

    CATEGORIES {
        int category_id PK
        string name
        string slug
    }
    PRODUCTS {
        int product_id PK
        int category_id FK
        string title
        decimal current_price
        int stock_quantity
    }
    PRICE_HISTORY {
        int history_id PK
        int product_id FK
        decimal old_price
        decimal new_price
        datetime changed_at
    }
    CUSTOMERS {
        int customer_id PK
        string email
        string password_hash
        string role
    }
    ORDERS {
        int order_id PK
        int customer_id FK
        datetime order_date
        decimal total_amount
        string status
    }
    ORDER_ITEMS {
        int order_item_id PK
        int order_id FK
        int product_id FK
        int quantity
        decimal unit_price
        decimal subtotal
    }
    CART_ITEMS {
        int cart_id PK
        int customer_id FK
        int product_id FK
        int quantity
    }
```

### 5.2. Relational Schema Specification
- $\textbf{categories}(\underline{\text{category\_id}}, \text{name}^*, \text{slug}^*, \text{description}, \text{created\_at})$
- $\textbf{products}(\underline{\text{product\_id}}, \textit{category\_id}, \text{title}, \text{description}, \text{current\_price}, \text{stock\_quantity}, \text{image\_url}, \text{rating\_rate}, \text{rating\_count}, \text{created\_at}, \text{updated\_at})$
- $\textbf{price\_history}(\underline{\text{history\_id}}, \textit{product\_id}, \text{old\_price}, \text{new\_price}, \text{price\_change}, \text{change\_reason}, \text{changed\_at})$
- $\textbf{customers}(\underline{\text{customer\_id}}, \text{full\_name}, \text{email}^*, \text{password\_hash}, \text{phone}, \text{address}, \text{role}, \text{created\_at})$
- $\textbf{orders}(\underline{\text{order\_id}}, \textit{customer\_id}, \text{order\_date}, \text{total\_amount}, \text{status}, \text{shipping\_address})$
- $\textbf{order\_items}(\underline{\text{order\_item\_id}}, \textit{order\_id}, \textit{product\_id}, \text{quantity}, \text{unit\_price}, \text{subtotal})$
- $\textbf{cart\_items}(\underline{\text{cart\_id}}, \textit{customer\_id}, \textit{product\_id}, \text{quantity}, \text{added\_at})$

---

## 6. Normalization Proof (1NF to 3NF & BCNF)

1. **First Normal Form (1NF):**
   - All columns hold strictly atomic values.
   - Multivalued composite JSON objects from external feeds (`rating: {rate, count}`) are decomposed into scalar fields `rating_rate` and `rating_count`.
2. **Second Normal Form (2NF):**
   - Elimination of partial key dependencies.
   - Order items and cart items are separated into dedicated associative tables, ensuring non-prime attributes depend on the entire primary key.
3. **Third Normal Form (3NF):**
   - Elimination of transitive dependencies.
   - In unnormalized designs, category metadata depends on `category_id`, which in turn depends on `product_id`. By factoring `categories` into an independent table, $\text{product\_id} \rightarrow \text{category\_id} \rightarrow \text{category\_name}$ is eliminated.
4. **Boyce-Codd Normal Form (BCNF):**
   - For every functional dependency $X \rightarrow Y$, $X$ is proven to be a superkey across all tables.

---

## 7. Implementation & Advanced DBMS Components

### 7.1. Database Triggers
```sql
-- Trigger 1: Automatic Price History Logging
CREATE TRIGGER trg_after_product_price_update
AFTER UPDATE ON products
FOR EACH ROW
BEGIN
    IF OLD.current_price != NEW.current_price THEN
        INSERT INTO price_history (
            product_id, old_price, new_price, price_change, change_reason, changed_at
        ) VALUES (
            NEW.product_id, OLD.current_price, NEW.current_price,
            ROUND(NEW.current_price - OLD.current_price, 2),
            COALESCE(@price_change_reason, 'Simulated Manual Revision'),
            NOW()
        );
    END IF;
END;
```

```sql
-- Trigger 2: Automatic Stock Deduction
CREATE TRIGGER trg_after_order_item_insert
AFTER INSERT ON order_items
FOR EACH ROW
BEGIN
    UPDATE products
    SET stock_quantity = GREATEST(0, stock_quantity - NEW.quantity)
    WHERE product_id = NEW.product_id;
END;
```

```sql
-- Trigger 3: Automatic Inventory Restoration on Cancellation
CREATE TRIGGER trg_after_order_cancel_restore_stock
AFTER UPDATE ON orders
FOR EACH ROW
BEGIN
    IF NEW.status = 'CANCELLED' AND OLD.status != 'CANCELLED' THEN
        UPDATE products p
        JOIN order_items oi ON p.product_id = oi.product_id
        SET p.stock_quantity = p.stock_quantity + oi.quantity
        WHERE oi.order_id = NEW.order_id;
    END IF;
END;
```

### 7.2. Analytical Views
- `vw_category_sales`: Pre-aggregates units sold and total revenue grouped by category, filtering out cancelled orders.
- `vw_product_analytics`: Computes lifetime unit sales, sales revenue, and historical price minimums and maximums per product.
- `vw_monthly_order_trends`: Tracks order volumes and average order values by calendar month.
- `vw_top_volatile_products`: Isolates items with multiple price movements and calculates price spread deltas.

### 7.3. Atomic Transaction Management
```python
with get_db_connection() as conn:
    conn.start_transaction()
    cursor = conn.cursor(dictionary=True)
    try:
        # Validate stock and calculate order sum
        cursor.execute("INSERT INTO orders (...) VALUES (...)")
        order_id = cursor.lastrowid
        cursor.execute("INSERT INTO order_items (...) SELECT ... FROM cart_items ...")
        cursor.execute("DELETE FROM cart_items WHERE customer_id = %s", (customer_id,))
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
```

---

## 8. Application Modules & UI Flow

1. **Homepage & Catalog Explorer (`/`, `/products`):**
   - Brand banner, feature overview, and dynamic search/filter controls.
   - Multi-criteria filtering by keyword, category, price range, and star rating.
   - Sorting by price (ascending/descending) and customer rating.
2. **Product Comparison Matrix (`/compare`):**
   - Side-by-side spec comparison for 2 to 4 products.
   - Automated identification and visual highlighting of the lowest-priced item.
3. **Time-Series Price Visualizer (`/products/<id>`):**
   - Interactive Chart.js line chart rendering historical price points.
   - Clear distinction between baseline API listings and simulated revisions.
4. **Customer Portal & Checkout (`/register`, `/login`, `/cart`, `/checkout`):**
   - Encrypted user registration and session-based authentication.
   - Interactive cart management with instant total computation.
   - Transactional checkout and printable invoice receipts (`/orders/<id>`) with cross-customer privacy protection.
5. **Business Intelligence Dashboard (`/analytics`):**
   - 6 KPI metric cards and 5 dynamic charts (Revenue trends, Category distribution, Top-selling products, Price spread, Order statuses).
6. **Administrative Suite (`/admin`):**
   - Catalog management (Add, Edit, Delete products).
   - Category administration.
   - Live price updates triggering automatic audit entries.
   - Order fulfillment status management (`PENDING`, `SHIPPED`, `DELIVERED`, `CANCELLED`).
   - One-click live synchronization with the external Fake Store API.

---

## 9. Comprehensive Testing & Verification Results

A rigorous automated test suite containing **60 test cases** across 5 test suites was executed against the live application and database:

```
Ran 60 tests in 1.935s.
Status: OK (ALL 60 TESTS PASSED)
```

### Test Suite Summary:
1. `test_phase2.py` (15 Tests):
   - MySQL connectivity, database table existence, foreign key integrity, product exploration, search, filtering, and sorting.
2. `test_phase3.py` (9 Tests):
   - Multi-product comparison matrix, lowest-price identification, price history API endpoints, trigger verification, and single-observation notice.
3. `test_phase4.py` (8 Tests):
   - Customer registration, login/logout, password hash security, cart operations, atomic checkout, order history, and privacy protection (403 Forbidden).
4. `test_phase5.py` (13 Tests):
   - Analytics KPI cards, SQL analytical views, 5 Chart.js data endpoints, admin authentication, catalog CRUD, order status progression, and Fake Store API synchronization.
5. `test_audit.py` (15 Tests):
   - End-to-end audit verifying connectivity, constraints, 3NF compliance, price triggers, checkout transactions, and security policies.

---

## 10. Limitations & Future Scope

### 10.1. Current Limitations
- **Simulated Payment Gateway:** Checkouts create order records without charging real monetary credit cards.
- **Single-Node Deployment:** Uses a single local MySQL server without master-slave replication or sharding.
- **Synchronous Ingestion:** External API synchronization runs within the HTTP request thread rather than an asynchronous Celery task queue.

### 10.2. Future Enhancements
- Integration with payment processing APIs (Stripe / Razorpay).
- Full-text search engine migration using Elasticsearch or MySQL Full-Text Search (`MATCH ... AGAINST`).
- Redis in-memory caching layer for high-throughput product catalog queries.
- Automated email order notifications and PDF invoice generation via Celery background workers.

---

## 11. Conclusion

**ShopScope – Smart E-commerce Product & Price Analytics System** fulfills all requirements of a collegiate Database Management Systems (DBMS) micro-project. By combining a normalized 3NF MySQL schema, automated database triggers, pre-computed analytical views, and ACID-compliant transactional checkout with an intuitive full-stack web application, the project bridges the gap between database theory and professional software engineering.
