# ShopScope: Relational Schema & Data Dictionary
## College DBMS Micro-Project Logical Database Specification

---

## 1. Formal Relational Schema Notation

The relational model represents data as a collection of relations (tables). The schema below follows standard academic database notation:
- **Primary Keys (PK)** are underlined: $\underline{\text{attribute}}$.
- **Foreign Keys (FK)** are italicized with reference arrows: $\textit{attribute} \rightarrow \text{TargetTable(TargetPK)}$.
- **Unique Candidate Keys (AK)** are designated with an asterisk ($*$).

$$
\begin{aligned}
\textbf{categories}&(\underline{\text{category\_id}}, \text{name}^*, \text{slug}^*, \text{description}, \text{created\_at}) \\
\textbf{products}&(\underline{\text{product\_id}}, \textit{category\_id} \rightarrow \textbf{categories}(\text{category\_id}), \text{title}, \text{description}, \text{current\_price}, \text{stock\_quantity}, \\
&\quad \text{image\_url}, \text{rating\_rate}, \text{rating\_count}, \text{created\_at}, \text{updated\_at}) \\
\textbf{price\_history}&(\underline{\text{history\_id}}, \textit{product\_id} \rightarrow \textbf{products}(\text{product\_id}), \text{old\_price}, \text{new\_price}, \text{price\_change}, \text{change\_reason}, \text{changed\_at}) \\
\textbf{customers}&(\underline{\text{customer\_id}}, \text{full\_name}, \text{email}^*, \text{password\_hash}, \text{phone}, \text{address}, \text{role}, \text{created\_at}) \\
\textbf{orders}&(\underline{\text{order\_id}}, \textit{customer\_id} \rightarrow \textbf{customers}(\text{customer\_id}), \text{order\_date}, \text{total\_amount}, \text{status}, \text{shipping\_address}) \\
\textbf{order\_items}&(\underline{\text{order\_item\_id}}, \textit{order\_id} \rightarrow \textbf{orders}(\text{order\_id}), \textit{product\_id} \rightarrow \textbf{products}(\text{product\_id}), \text{quantity}, \text{unit\_price}, \text{subtotal}) \\
\textbf{cart\_items}&(\underline{\text{cart\_id}}, \textit{customer\_id} \rightarrow \textbf{customers}(\text{customer\_id}), \textit{product\_id} \rightarrow \textbf{products}(\text{product\_id}), \text{quantity}, \text{added\_at})
\end{aligned}
$$

---

## 2. Complete Data Dictionary

### 2.1. Table: `categories`
Stores product taxonomies and classification hierarchy.

| Column Name | SQL Data Type | Nullable | Key / Constraint | Default Value | Description |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `category_id` | `INT` | NO | **PK**, `AUTO_INCREMENT` | — | Surrogate primary key for category |
| `name` | `VARCHAR(100)` | NO | **AK (UNIQUE)** | — | Category display title |
| `slug` | `VARCHAR(100)` | NO | **AK (UNIQUE)** | — | URL-sanitized identifier slug |
| `description` | `TEXT` | YES | None | `NULL` | Detailed description of taxonomy |
| `created_at` | `DATETIME` | YES | None | `CURRENT_TIMESTAMP` | Timestamp of category addition |

---

### 2.2. Table: `products`
Stores commercial items offered in the catalog.

| Column Name | SQL Data Type | Nullable | Key / Constraint | Default Value | Description |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `product_id` | `INT` | NO | **PK**, `AUTO_INCREMENT` | — | Surrogate primary key for product |
| `category_id` | `INT` | NO | **FK** $\rightarrow$ `categories(category_id)` | — | References parent category |
| `title` | `VARCHAR(255)` | NO | None | — | Item headline name / title |
| `description` | `TEXT` | YES | None | `NULL` | Long-form specification text |
| `current_price` | `DECIMAL(10,2)`| NO | `CHECK (current_price >= 0)` | — | Active sales price |
| `stock_quantity`| `INT` | NO | `CHECK (stock_quantity >= 0)` | `50` | Inventory balance units |
| `image_url` | `VARCHAR(500)` | YES | None | `NULL` | Web URL to product thumbnail |
| `rating_rate` | `DECIMAL(3,2)` | YES | `CHECK (rating_rate BETWEEN 0 AND 5)`| `0.00` | Average star score (0 to 5) |
| `rating_count` | `INT` | YES | `CHECK (rating_count >= 0)` | `0` | Number of verified customer reviews |
| `created_at` | `DATETIME` | YES | None | `CURRENT_TIMESTAMP` | Initial ingestion timestamp |
| `updated_at` | `DATETIME` | YES | None | `CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | Auto-updating modification time |

- **Foreign Key Behavior:**
  - `fk_products_category`: `ON UPDATE CASCADE ON DELETE RESTRICT`. Restricts deletion of categories containing products.
- **Indices:**
  - `idx_products_category` ON `(category_id)`
  - `idx_products_price` ON `(current_price)`
  - `idx_products_rating` ON `(rating_rate)`

---

### 2.3. Table: `price_history`
Maintains an immutable time-series audit trail of all product price movements.

| Column Name | SQL Data Type | Nullable | Key / Constraint | Default Value | Description |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `history_id` | `INT` | NO | **PK**, `AUTO_INCREMENT` | — | Surrogate audit sequence key |
| `product_id` | `INT` | NO | **FK** $\rightarrow$ `products(product_id)` | — | References audited product |
| `old_price` | `DECIMAL(10,2)`| NO | None | — | Prior retail price |
| `new_price` | `DECIMAL(10,2)`| NO | None | — | Newly enacted retail price |
| `price_change` | `DECIMAL(10,2)`| NO | None | — | Absolute price swing delta |
| `change_reason`| `VARCHAR(150)` | YES | None | `'Market Adjustment'` | Revision trigger reason |
| `changed_at` | `DATETIME` | YES | None | `CURRENT_TIMESTAMP` | Exact wall-clock audit timestamp |

- **Foreign Key Behavior:**
  - `fk_price_history_product`: `ON UPDATE CASCADE ON DELETE CASCADE`.
- **Indices:**
  - `idx_price_history_product_date` ON `(product_id, changed_at)` (optimizes time-series range queries).

---

### 2.4. Table: `customers`
Stores user identities, authorization roles, and hashed credentials.

| Column Name | SQL Data Type | Nullable | Key / Constraint | Default Value | Description |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `customer_id` | `INT` | NO | **PK**, `AUTO_INCREMENT` | — | Surrogate customer identifier |
| `full_name` | `VARCHAR(150)` | NO | None | — | Customer full name |
| `email` | `VARCHAR(150)` | NO | **AK (UNIQUE)** | — | Primary user login handle |
| `password_hash`| `VARCHAR(255)` | NO | None | — | `scrypt` cryptographic digest |
| `phone` | `VARCHAR(25)` | YES | None | `NULL` | Telephone contact number |
| `address` | `TEXT` | YES | None | `NULL` | Default billing / home address |
| `role` | `ENUM` | NO | `'customer'`, `'admin'` | `'customer'` | Role-based access control tier |
| `created_at` | `DATETIME` | YES | None | `CURRENT_TIMESTAMP` | Account registration timestamp |

- **Indices:**
  - `idx_customers_email` ON `(email)` (accelerates login lookup to $O(\log N)$).

---

### 2.5. Table: `orders`
Header records for confirmed purchases.

| Column Name | SQL Data Type | Nullable | Key / Constraint | Default Value | Description |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `order_id` | `INT` | NO | **PK**, `AUTO_INCREMENT` | — | Order invoice identifier |
| `customer_id` | `INT` | NO | **FK** $\rightarrow$ `customers(customer_id)` | — | Ordering buyer account |
| `order_date` | `DATETIME` | YES | None | `CURRENT_TIMESTAMP` | Transaction execution time |
| `total_amount` | `DECIMAL(10,2)`| NO | `CHECK (total_amount >= 0)` | `0.00` | Final payable balance |
| `status` | `ENUM` | NO | `PENDING, PROCESSING, SHIPPED, DELIVERED, CANCELLED` | `'PENDING'` | Current order status |
| `shipping_address`| `TEXT` | NO | None | — | Immutable destination snapshot |

- **Foreign Key Behavior:**
  - `fk_orders_customer`: `ON UPDATE CASCADE ON DELETE CASCADE`.
- **Indices:**
  - `idx_orders_customer_date` ON `(customer_id, order_date)`
  - `idx_orders_status` ON `(status)`

---

### 2.6. Table: `order_items`
Associative line-item table recording products within an order.

| Column Name | SQL Data Type | Nullable | Key / Constraint | Default Value | Description |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `order_item_id`| `INT` | NO | **PK**, `AUTO_INCREMENT` | — | Unique line-item ID |
| `order_id` | `INT` | NO | **FK** $\rightarrow$ `orders(order_id)` | — | Parent order header |
| `product_id` | `INT` | NO | **FK** $\rightarrow$ `products(product_id)` | — | Referenced catalog product |
| `quantity` | `INT` | NO | `CHECK (quantity > 0)` | `1` | Count of purchased units |
| `unit_price` | `DECIMAL(10,2)`| NO | `CHECK (unit_price >= 0)` | — | Historical price snapshot |
| `subtotal` | `DECIMAL(10,2)`| NO | `CHECK (subtotal >= 0)` | — | $\text{quantity} \times \text{unit\_price}$ |

- **Foreign Key Behavior:**
  - `fk_order_items_order`: `ON UPDATE CASCADE ON DELETE CASCADE`
  - `fk_order_items_product`: `ON UPDATE CASCADE ON DELETE RESTRICT` (protects historical orders from product deletion)
- **Indices:**
  - `idx_order_items_order` ON `(order_id)`
  - `idx_order_items_product` ON `(product_id)`

---

### 2.7. Table: `cart_items`
Persistent shopping cart session storage.

| Column Name | SQL Data Type | Nullable | Key / Constraint | Default Value | Description |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `cart_id` | `INT` | NO | **PK**, `AUTO_INCREMENT` | — | Surrogate cart line ID |
| `customer_id` | `INT` | NO | **FK** $\rightarrow$ `customers(customer_id)` | — | Owning buyer account |
| `product_id` | `INT` | NO | **FK** $\rightarrow$ `products(product_id)` | — | Intended product |
| `quantity` | `INT` | NO | `CHECK (quantity > 0)` | `1` | Desired purchase count |
| `added_at` | `DATETIME` | YES | None | `CURRENT_TIMESTAMP` | Creation timestamp |

- **Foreign Key Behavior:**
  - `fk_cart_items_customer`: `ON UPDATE CASCADE ON DELETE CASCADE`
  - `fk_cart_items_product`: `ON UPDATE CASCADE ON DELETE CASCADE`
- **Constraints & Indices:**
  - `uq_customer_product`: Composite `UNIQUE (customer_id, product_id)` ensures duplicate additions increment quantity rather than creating separate rows.

---

## 3. Storage Engine & Character Set

- **Storage Engine:** `InnoDB`
  - Guarantees complete ACID compliance.
  - Row-level locking for high concurrency.
  - Native foreign key referential integrity enforcement.
  - Multi-version concurrency control (MVCC).
- **Character Set & Collation:**
  - `utf8mb4` with `utf8mb4_unicode_ci` (supports international product titles, accented customer names, and emojis).
