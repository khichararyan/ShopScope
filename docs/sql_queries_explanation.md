# ShopScope: SQL Queries & Relational Operations Guide
## College DBMS Micro-Project Query Architecture & Theoretical Analysis

---

## 1. Overview of Project Query Architecture

The **ShopScope** backend interacts with MySQL exclusively through strict, parameterized SQL statements executed via `mysql-connector-python`. No Object-Relational Mapping (ORM) abstraction layer is used, ensuring full visibility into SQL query design, index utilization, and relational algebra operations.

This guide catalogs every primary SQL pattern implemented in the project, categorized by academic criteria:
1. Multi-Table Relational Joins (`INNER JOIN`, `LEFT JOIN`).
2. Aggregation & Grouping (`GROUP BY`, `HAVING`).
3. Standard Aggregate Functions (`COUNT`, `SUM`, `AVG`, `MIN`, `MAX`).
4. Subqueries (Scalar, Nested, and Correlated).
5. Parameterized Dynamic Search & Filtering Queries.
6. Analytical Database Views (`CREATE OR REPLACE VIEW`).
7. Database Triggers (`AFTER UPDATE`, `AFTER INSERT`).
8. Stored Procedures & Atomic Transactions (`START TRANSACTION`, `COMMIT`, `ROLLBACK`).

---

## 2. Multi-Table Relational Joins

### 2.1. Two-Table `INNER JOIN` (Product Catalog Exploration)
- **Use Case:** Fetches product details combined with parent category metadata for display on the catalog grid.
- **SQL Implementation:**
  ```sql
  SELECT 
      p.product_id,
      p.title,
      p.current_price,
      p.stock_quantity,
      p.image_url,
      p.rating_rate,
      p.rating_count,
      c.name AS category_name,
      c.slug AS category_slug
  FROM products p
  INNER JOIN categories c ON p.category_id = c.category_id
  ORDER BY p.product_id ASC;
  ```
- **Relational Algebra:**
  $$\Pi_{\text{p.product\_id}, \text{p.title}, \dots, \text{c.name}}(\text{products} \bowtie_{\text{products.category\_id} = \text{categories.category\_id}} \text{categories})$$
- **Technical Analysis:**
  Uses the indexed foreign key `idx_products_category` on `products(category_id)` to join against the primary key clustered index on `categories(category_id)`. Time complexity is $O(N \log M)$ or $O(N)$ with hash join.

---

### 2.2. Multi-Table `LEFT OUTER JOIN` (Customer Cart Summary)
- **Use Case:** Displays all items currently in a customer's shopping cart along with live product pricing and title.
- **SQL Implementation:**
  ```sql
  SELECT 
      ci.cart_id,
      ci.customer_id,
      ci.product_id,
      ci.quantity,
      p.title,
      p.current_price,
      p.stock_quantity,
      p.image_url,
      ROUND(ci.quantity * p.current_price, 2) AS subtotal
  FROM cart_items ci
  LEFT JOIN products p ON ci.product_id = p.product_id
  WHERE ci.customer_id = %s
  ORDER BY ci.added_at DESC;
  ```
- **Technical Analysis:**
  A `LEFT JOIN` preserves all rows in `cart_items` even if a catalog reference were temporarily unindexed, guaranteeing that no customer cart item vanishes silently.

---

### 2.3. Three-Table Composite `JOIN` (Order Invoice Details)
- **Use Case:** Renders an itemized invoice for a specific order.
- **SQL Implementation:**
  ```sql
  SELECT 
      oi.order_item_id,
      oi.quantity,
      oi.unit_price,
      oi.subtotal,
      p.product_id,
      p.title,
      p.image_url,
      c.name AS category_name
  FROM order_items oi
  JOIN products p ON oi.product_id = p.product_id
  JOIN categories c ON p.category_id = c.category_id
  WHERE oi.order_id = %s;
  ```
- **Technical Analysis:**
  Note that `oi.unit_price` is selected from `order_items` rather than `p.current_price`. This respects 3NF point-in-time preservation: subsequent price changes to `products` never alter the historical invoice line amounts.

---

## 3. Aggregation, Grouping & Filtering (`GROUP BY` & `HAVING`)

### 3.1. Revenue & Sales Distribution by Category
- **Use Case:** Powers the Category Sales Distribution donut chart on the Analytics dashboard.
- **SQL Implementation:**
  ```sql
  SELECT 
      c.name AS category_name,
      COALESCE(SUM(oi.quantity), 0) AS total_units_sold,
      COALESCE(SUM(oi.subtotal), 0.00) AS total_revenue
  FROM categories c
  LEFT JOIN products p ON c.category_id = p.category_id
  LEFT JOIN order_items oi ON p.product_id = oi.product_id
  LEFT JOIN orders o ON oi.order_id = o.order_id AND o.status != 'CANCELLED'
  GROUP BY c.category_id, c.name
  ORDER BY total_revenue DESC;
  ```
- **Technical Analysis:**
  `COALESCE` handles `NULL` values resulting from categories with zero historical sales. The condition `o.status != 'CANCELLED'` ensures cancelled orders do not inflate reported revenue figures.

---

### 3.2. Top Volatile Products with `HAVING` Filter
- **Use Case:** Identifies products with multiple price adjustments and calculates the price spread.
- **SQL Implementation:**
  ```sql
  SELECT 
      p.product_id,
      p.title,
      c.name AS category_name,
      p.current_price,
      MIN(ph.new_price) AS lowest_price,
      MAX(ph.new_price) AS highest_price,
      ROUND(MAX(ph.new_price) - MIN(ph.new_price), 2) AS price_spread,
      COUNT(ph.history_id) AS price_adjustments_count
  FROM products p
  JOIN categories c ON p.category_id = c.category_id
  JOIN price_history ph ON p.product_id = ph.product_id
  GROUP BY p.product_id, p.title, c.name, p.current_price
  HAVING COUNT(ph.history_id) > 1
  ORDER BY price_spread DESC;
  ```
- **Technical Analysis:**
  - `WHERE` filters rows before grouping; `HAVING` filters aggregated groups after the grouping has occurred.
  - The clause `HAVING COUNT(ph.history_id) > 1` eliminates products with only an initial listing price, isolating items with active price volatility.

---

## 4. Aggregate Functions (`COUNT`, `SUM`, `AVG`, `MIN`, `MAX`)

The analytics summary KPI cards execute a consolidated single-pass aggregation query:

```sql
SELECT 
    (SELECT COUNT(*) FROM products) AS total_products,
    (SELECT COUNT(*) FROM categories) AS total_categories,
    (SELECT COUNT(*) FROM customers WHERE role = 'customer') AS total_customers,
    (SELECT COUNT(*) FROM orders) AS total_orders,
    (SELECT COALESCE(SUM(total_amount), 0.00) FROM orders WHERE status != 'CANCELLED') AS total_revenue,
    (SELECT COALESCE(AVG(current_price), 0.00) FROM products) AS avg_product_price,
    (SELECT COALESCE(MIN(current_price), 0.00) FROM products) AS min_product_price,
    (SELECT COALESCE(MAX(current_price), 0.00) FROM products) AS max_product_price;
```

---

## 5. Subqueries & Nested Relational Expressions

### 5.1. Correlated Subquery (Top 5 Best-Selling Products)
- **Use Case:** Generates the bar chart of top-selling products by units sold.
- **SQL Implementation:**
  ```sql
  SELECT 
      p.product_id,
      p.title,
      c.name AS category_name,
      COALESCE(SUM(oi.quantity), 0) AS total_units_sold,
      COALESCE(SUM(oi.subtotal), 0.00) AS total_revenue
  FROM products p
  JOIN categories c ON p.category_id = c.category_id
  JOIN order_items oi ON p.product_id = oi.product_id
  JOIN orders o ON oi.order_id = o.order_id
  WHERE o.status != 'CANCELLED'
  GROUP BY p.product_id, p.title, c.name
  ORDER BY total_units_sold DESC
  LIMIT 5;
  ```

---

### 5.2. Scalar Subquery in Order Total Calculation
- **Use Case:** Calculating total order amount from line items directly in SQL during checkout:
  ```sql
  SELECT COALESCE(SUM(ci.quantity * p.current_price), 0.00)
  FROM cart_items ci
  JOIN products p ON ci.product_id = p.product_id
  WHERE ci.customer_id = %s;
  ```

---

## 6. Dynamic Parameterized Search & Filtering

To protect against SQL Injection (SQLi), all dynamic user inputs are passed as parameters using `%s` placeholders.

### 6.1. Product Exploration Query Assembly
```python
query = """
    SELECT p.product_id, p.title, p.current_price, p.stock_quantity,
           p.image_url, p.rating_rate, p.rating_count,
           c.name AS category_name, c.slug AS category_slug
    FROM products p
    JOIN categories c ON p.category_id = c.category_id
    WHERE 1=1
"""
params = []

if keyword:
    query += " AND (p.title LIKE %s OR p.description LIKE %s)"
    params.extend([f"%{keyword}%", f"%{keyword}%"])

if category_id:
    query += " AND p.category_id = %s"
    params.append(category_id)

if min_price is not None:
    query += " AND p.current_price >= %s"
    params.append(min_price)

if max_price is not None:
    query += " AND p.current_price <= %s"
    params.append(max_price)

if min_rating is not None:
    query += " AND p.rating_rate >= %s"
    params.append(min_rating)
```
- **Security Assessment:**
  By strictly parameterizing values through `%s` and never using string interpolation or `f-strings`, SQL injection vectors (e.g., `' OR '1'='1`) are rendered inert.

---

## 7. Analytical Database Views

ShopScope defines 4 persistent analytical views to optimize read performance and encapsulate complex query definitions:

### 7.1. View: `vw_category_sales`
```sql
CREATE OR REPLACE VIEW vw_category_sales AS
SELECT 
    c.category_id,
    c.name AS category_name,
    COUNT(DISTINCT p.product_id) AS total_products,
    COALESCE(SUM(oi.quantity), 0) AS total_units_sold,
    COALESCE(SUM(oi.subtotal), 0.00) AS total_revenue
FROM categories c
LEFT JOIN products p ON c.category_id = p.category_id
LEFT JOIN order_items oi ON p.product_id = oi.product_id
LEFT JOIN orders o ON oi.order_id = o.order_id AND o.status != 'CANCELLED'
GROUP BY c.category_id, c.name;
```

### 7.2. View: `vw_monthly_order_trends`
```sql
CREATE OR REPLACE VIEW vw_monthly_order_trends AS
SELECT 
    DATE_FORMAT(order_date, '%Y-%m') AS order_month,
    COUNT(order_id) AS total_orders,
    COALESCE(SUM(total_amount), 0.00) AS total_revenue,
    COALESCE(AVG(total_amount), 0.00) AS average_order_value
FROM orders
WHERE status != 'CANCELLED'
GROUP BY DATE_FORMAT(order_date, '%Y-%m')
ORDER BY order_month ASC;
```

---

## 8. Database Triggers

### 8.1. Price History Audit Trigger (`trg_after_product_price_update`)
```sql
CREATE TRIGGER trg_after_product_price_update
AFTER UPDATE ON products
FOR EACH ROW
BEGIN
    IF OLD.current_price != NEW.current_price THEN
        INSERT INTO price_history (
            product_id,
            old_price,
            new_price,
            price_change,
            change_reason,
            changed_at
        ) VALUES (
            NEW.product_id,
            OLD.current_price,
            NEW.current_price,
            ROUND(NEW.current_price - OLD.current_price, 2),
            COALESCE(@price_change_reason, 'Simulated Manual Revision'),
            NOW()
        );
    END IF;
END;
```
- **Significance:** Ensures price changes made via the admin panel, an API sync, or direct SQL updates automatically generate an immutable audit record without requiring any application-level logging code.

---

## 9. Transaction Management & Stored Procedures

### 9.1. ACID Checkout via `sp_place_order`
```sql
CREATE PROCEDURE sp_place_order (
    IN p_customer_id INT,
    IN p_shipping_address TEXT,
    OUT p_order_id INT,
    OUT p_status_code VARCHAR(20),
    OUT p_message VARCHAR(255)
)
proc_label: BEGIN
    DECLARE v_cart_count INT DEFAULT 0;
    DECLARE v_total_amount DECIMAL(10, 2) DEFAULT 0.00;
    DECLARE v_insufficient_stock_count INT DEFAULT 0;

    -- Exit Handler rolls back on SQL exceptions
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_order_id = NULL;
        SET p_status_code = 'ERROR';
        SET p_message = 'Database error occurred during order processing.';
    END;

    -- Cart validation
    SELECT COUNT(*) INTO v_cart_count FROM cart_items WHERE customer_id = p_customer_id;
    IF v_cart_count = 0 THEN
        SET p_status_code = 'EMPTY_CART';
        LEAVE proc_label;
    END IF;

    -- Stock verification
    SELECT COUNT(*) INTO v_insufficient_stock_count
    FROM cart_items ci
    JOIN products p ON ci.product_id = p.product_id
    WHERE ci.customer_id = p_customer_id AND ci.quantity > p.stock_quantity;

    IF v_insufficient_stock_count > 0 THEN
        SET p_status_code = 'OUT_OF_STOCK';
        LEAVE proc_label;
    END IF;

    -- Atomic Transaction Execution
    START TRANSACTION;

    INSERT INTO orders (customer_id, order_date, total_amount, status, shipping_address)
    VALUES (p_customer_id, NOW(), v_total_amount, 'PENDING', p_shipping_address);

    SET p_order_id = LAST_INSERT_ID();

    INSERT INTO order_items (order_id, product_id, quantity, unit_price, subtotal)
    SELECT p_order_id, ci.product_id, ci.quantity, p.current_price, ROUND(ci.quantity * p.current_price, 2)
    FROM cart_items ci
    JOIN products p ON ci.product_id = p.product_id
    WHERE ci.customer_id = p_customer_id;

    DELETE FROM cart_items WHERE customer_id = p_customer_id;

    COMMIT;

    SET p_status_code = 'SUCCESS';
    SET p_message = 'Order successfully placed.';
END;
```
- **ACID Guarantees:**
  - **Atomicity:** Either all lines of the order are persisted and cart emptied, or everything rolls back.
  - **Consistency:** Foreign keys and non-negative constraints are maintained.
  - **Isolation:** Managed via InnoDB repeatable-read transaction isolation.
  - **Durability:** Committed transactions are committed to the InnoDB redo log.
