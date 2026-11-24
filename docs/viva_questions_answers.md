# ShopScope: DBMS Viva Questions & Answers Comprehensive Guide
## Academic Oral Examination & Defense Preparation

---

### Q1: What is the primary purpose and architecture of ShopScope?
**Answer:**
ShopScope is a full-stack e-commerce catalog exploration, multi-product comparison, and time-series price analytics system. It is designed as a college DBMS micro-project demonstrating an industrial-grade MySQL relational database implementing 3NF normalization, automated database triggers, pre-computed analytical views, stored procedures, ACID-compliant transactions, and parameterized SQL queries.

---

### Q2: What normal form is the ShopScope database in, and why?
**Answer:**
The schema is strictly in **Third Normal Form (3NF)** and satisfies **Boyce-Codd Normal Form (BCNF)**:
1. **1NF:** All attribute values are atomic scalars (e.g., product ratings are split into `rating_rate` and `rating_count`; line items are discrete rows).
2. **2NF:** It is in 1NF and contains no partial dependencies on composite keys. Order items and cart items are separated into distinct associative tables.
3. **3NF:** It is in 2NF and contains no transitive dependencies. Category information (`name`, `slug`, `description`) is factored out of `products` into a dedicated `categories` table.
4. **BCNF:** Every functional determinant across all 7 relations is a candidate key.

---

### Q3: What is the difference between a Natural Key and a Surrogate Key? Which did you use?
**Answer:**
- A **Natural Key** is an attribute that exists inherently in the real-world domain (e.g., a customer's email address or a product's barcode).
- A **Surrogate Key** is an artificially generated, system-assigned identifier with no intrinsic domain meaning (e.g., `INT AUTO_INCREMENT` `product_id`).
- **In ShopScope:** We used surrogate keys (`product_id`, `order_id`, `category_id`, `customer_id`) as primary keys for optimal integer index performance and foreign key joins, while enforcing natural candidate key uniqueness through unique constraints (`email UNIQUE`, `name UNIQUE`).

---

### Q4: Explain the difference between `ON DELETE CASCADE` and `ON DELETE RESTRICT` using examples from your project.
**Answer:**
- **`ON DELETE CASCADE`:** When the parent row is deleted, MySQL automatically deletes all referencing child rows.
  - *Example in ShopScope:* In `orders` $\rightarrow$ `order_items`, deleting an order cascades to remove its constituent order items, preventing orphan rows.
- **`ON DELETE RESTRICT`:** MySQL blocks and rejects the deletion of the parent row as long as referencing child rows exist.
  - *Example in ShopScope:* In `products` $\rightarrow$ `order_items`, if a product has been purchased in historical orders, attempting to delete it is rejected (`RESTRICT`). This protects financial accounting records and customer receipts from corruption.

---

### Q5: What is a Database Trigger? What triggers are implemented in ShopScope?
**Answer:**
A trigger is a set of procedural SQL statements automatically executed by the database engine in response to a specific DML event (`INSERT`, `UPDATE`, `DELETE`) on a specified table.
In ShopScope, we implemented 3 triggers:
1. `trg_after_product_price_update`: Fires `AFTER UPDATE ON products`. If `OLD.current_price != NEW.current_price`, it automatically logs the old price, new price, difference, and timestamp into `price_history`.
2. `trg_after_order_item_insert`: Fires `AFTER INSERT ON order_items` to automatically deduct inventory units from `products.stock_quantity`.
3. `trg_after_order_cancel_restore_stock`: Fires `AFTER UPDATE ON orders`. If `status` transitions to `'CANCELLED'`, it restores the product inventory.

---

### Q6: Why did you use an `AFTER UPDATE` trigger instead of a `BEFORE UPDATE` trigger for price logging?
**Answer:**
`BEFORE UPDATE` triggers execute prior to data validation and constraint checking on the target table. If the update subsequently fails (e.g., due to a check constraint violation like `current_price < 0`), a `BEFORE` trigger would have logged an invalid price change. Using `AFTER UPDATE` guarantees that the price change was successfully applied and committed before recording it into `price_history`.

---

### Q7: What are ACID properties, and how are they guaranteed in your checkout process?
**Answer:**
ACID represents the fundamental requirements for reliable database transactions:
1. **Atomicity:** The checkout creates an order in `orders`, inserts multiple rows into `order_items`, and deletes rows from `cart_items`. Wrapped in `START TRANSACTION`, if any step fails, `ROLLBACK` executes, ensuring no partial or corrupted order remains.
2. **Consistency:** Foreign key relationships, check constraints (`quantity > 0`, `current_price >= 0`), and unique constraints are preserved before and after the transaction.
3. **Isolation:** MySQL's default `REPEATABLE READ` transaction isolation ensures concurrent transactions cannot read uncommitted, dirty states.
4. **Durability:** Once `COMMIT` executes, all data modifications are permanently written to the InnoDB write-ahead redo log on disk.

---

### Q8: What is a Database View? How does it differ from a base table?
**Answer:**
A View is a virtual table defined by a stored SQL `SELECT` query. It does not store physical rows on disk (unlike a base table); instead, it executes dynamically when queried.
In ShopScope, we defined views such as `vw_category_sales` and `vw_monthly_order_trends` to encapsulate complex multi-table joins and aggregations, simplifying reporting queries and decoupling frontend analytics from underlying table changes.

---

### Q9: What is the difference between a Clustered Index and a Secondary Index in MySQL InnoDB?
**Answer:**
- **Clustered Index:** In InnoDB, the primary key forms the clustered index. The actual leaf nodes of the B+Tree contain the complete physical row data. Every table has exactly one clustered index.
- **Secondary Index:** Non-primary indices (e.g., `idx_products_category`, `idx_customers_email`). The leaf nodes of a secondary index store the indexed column values and a pointer back to the primary key, requiring a "bookmark lookup" to fetch full row data unless covered by the index.

---

### Q10: Why did you create an index on `(product_id, changed_at)` in `price_history`?
**Answer:**
This is a composite B+Tree index. Product price histories are queried by filtering on `product_id` and ordering by `changed_at ASC` (e.g., `WHERE product_id = %s ORDER BY changed_at ASC`). The composite index allows MySQL to perform an index seek on `product_id` and scan the already-sorted `changed_at` entries directly from the index tree without needing an expensive external filesort operation ($O(N \log N)$ saved).

---

### Q11: What is SQL Injection (SQLi), and how does ShopScope prevent it?
**Answer:**
SQL Injection occurs when untrusted user input is concatenated directly into a raw SQL query string, allowing an attacker to manipulate the query syntax (e.g., entering `' OR '1'='1`).
In ShopScope, SQL injection is completely prevented because **all dynamic queries use parameterized queries** via `mysql-connector-python` with `%s` parameter markers. Parameters are passed separately to the database engine as pure data values, never interpreted as executable SQL code.

---

### Q12: How is customer password security implemented in ShopScope?
**Answer:**
Plaintext passwords are never stored in the database. ShopScope uses Werkzeug's `generate_password_hash` implementation using the cryptographic **scrypt** key derivation function (`scrypt:32768:8:1`).
- Scrypt is memory-hard and computationally expensive, making brute-force and GPU-accelerated dictionary attacks infeasible.
- Each password receives a unique random cryptographic salt, preventing precomputed Rainbow Table attacks.
- Authentication uses `check_password_hash` to compare the constant-time hash digest.

---

### Q13: What is the difference between `WHERE` and `HAVING` in SQL?
**Answer:**
- **`WHERE`:** Filters individual rows *before* any grouping or aggregation takes place.
- **`HAVING`:** Filters aggregated groups *after* the `GROUP BY` clause has collapsed rows into summary sets.
- *Example in ShopScope:*
  ```sql
  SELECT product_id, COUNT(history_id) 
  FROM price_history 
  WHERE changed_at >= '2026-01-01'  -- Row-level filter
  GROUP BY product_id 
  HAVING COUNT(history_id) > 1;     -- Group-level filter
  ```

---

### Q14: Why do you store `unit_price` in `order_items` when `products` already has `current_price`?
**Answer:**
To avoid a critical update anomaly and preserve point-in-time financial truth. Product prices fluctuate over time. If `order_items` did not store the historical `unit_price` at the instant of checkout, any future change to `products.current_price` would retroactively modify the recorded cost, subtotals, and total invoice balances of all past orders placed by customers.

---

### Q15: How does the Fake Store API data ingestion process work?
**Answer:**
1. A Python client (`database/seed.py`) issues an HTTP GET request to `https://fakestoreapi.com/products`.
2. The seeder parses the JSON payload, resolves categories, and upserts them into `categories`.
3. It maps nested properties (`rating: {rate, count}`) into atomic columns (`rating_rate`, `rating_count`) in `products`.
4. It deduplicates based on product title so re-synchronization does not create duplicate catalog records.
5. It inserts a baseline price observation into `price_history` tagged with `'Initial Catalog Listing'`.

---

### Q16: What is Database Connection Pooling, and why is it used in ShopScope?
**Answer:**
Establishing a new TCP/IP connection and authenticating with MySQL for every incoming HTTP request incurs significant latency and CPU overhead.
ShopScope implements connection pooling via `mysql.connector.pooling.MySQLConnectionPool` (`pool_size=5`). Active connections are held in memory and reused across HTTP requests, drastically reducing connection overhead and supporting higher concurrent throughput.

---

### Q17: What is the difference between `COUNT(*)`, `COUNT(column)`, and `COUNT(DISTINCT column)`?
**Answer:**
- `COUNT(*)`: Returns the total number of rows matching the query, including rows with `NULL` column values.
- `COUNT(column)`: Returns the count of rows where the specified column is not `NULL`.
- `COUNT(DISTINCT column)`: Returns the count of unique, non-null values in that column (e.g., `COUNT(DISTINCT p.product_id)` in `vw_category_sales`).

---

### Q18: What is a Stored Procedure, and how is it used in ShopScope?
**Answer:**
A stored procedure is a precompiled collection of SQL statements and procedural control logic (conditions, loops, error handlers) stored on the database server.
In ShopScope, `sp_place_order` encapsulates the entire checkout logic: validating cart non-emptiness, verifying stock availability, inserting the order header and line items, deleting cart items, handling exceptions via `DECLARE EXIT HANDLER FOR SQLEXCEPTION`, and executing `ROLLBACK` on failure.

---

### Q19: Why was MySQL chosen over NoSQL (like MongoDB) for this application?
**Answer:**
1. **Financial & Relational Integrity:** E-commerce systems require strict referential integrity between customers, orders, order items, and products.
2. **ACID Transactions:** Financial checkouts require multi-table atomic transactions that guarantee zero inventory drift or orphan order lines.
3. **Structured Analytical Querying:** Complex analytical aggregation (joins across categories, order items, and price history) is naturally suited for relational SQL and indexed views.

---

### Q20: How does the application protect against cross-customer order snooping?
**Answer:**
In `routes/order_routes.py`, when a user accesses `/orders/<order_id>`, the server checks:
```python
if order['customer_id'] != session['user_id'] and session.get('user_role') != 'admin':
    abort(403)
```
Even if a customer guesses a valid sequential `order_id` in the URL, the application verifies the ownership against the authenticated session token and rejects unauthorized access with an HTTP 403 Forbidden status.

---

### Q21: What is the purpose of the `slug` column in the `categories` table?
**Answer:**
A slug is a URL-friendly, sanitized string (e.g., `'mens-clothing'` for `"men's clothing"`) without spaces or special characters. It enables clean, search-engine-friendly URLs and serves as an alternate unique candidate key for indexing and programmatic lookup.

---

### Q22: What happens if an order status is updated to 'CANCELLED'?
**Answer:**
The trigger `trg_after_order_cancel_restore_stock` fires. It detects that `NEW.status = 'CANCELLED' AND OLD.status != 'CANCELLED'`, joins `order_items` for that order, and increments `products.stock_quantity` by the corresponding line item quantities, automatically restoring warehouse inventory.

---

### Q23: How are cancelled orders handled in the Analytics Dashboard?
**Answer:**
All revenue calculation queries explicitly include the filter condition `WHERE status != 'CANCELLED'`. This prevents cancelled or refunded orders from inflating reported gross revenue, average order value, or category sales totals.

---

### Q24: What is the time complexity of the product search and filtering queries?
**Answer:**
- With indices on `category_id`, `current_price`, and `rating_rate`, range and equality lookups run in logarithmic time $O(\log N)$ via B+Tree traversal.
- The `LIKE %keyword%` wildcard search performs a partial index scan or table scan $O(N)$ for text matching. For large enterprise scale, this would be upgraded to MySQL Full-Text Search (`MATCH ... AGAINST`).

---

### Q25: What are the main limitations of the current implementation and potential future enhancements?
**Answer:**
- **Current Limitations:** Checkouts and payments are simulated; single-node MySQL deployment; synchronous external API fetching.
- **Future Enhancements:** Integration with real payment gateways (Stripe/PayPal), automated email invoice delivery via SMTP, Redis caching for hot product catalogs, full-text Elasticsearch indexing, and real-time inventory webhooks.
