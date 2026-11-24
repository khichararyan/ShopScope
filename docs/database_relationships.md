# ShopScope: Database Relationships & Referential Integrity
## College DBMS Micro-Project Structural Relationship Analysis

---

## 1. Overview of Relational Interconnections

In a relational database, business logic and data dependencies are formalized through **relationships**. Relationships enforce how entities connect to one another, prevent orphan records, and maintain referential integrity across transactional modifications.

In **ShopScope**, relationships are divided into:
1. **One-to-Many ($1:N$) Relationships** (Parent-child hierarchical dependencies).
2. **Many-to-Many ($M:N$) Relationships** (Decomposed into pairs of $1:N$ relationships via associative junction tables).

---

## 2. One-to-Many ($1:N$) Relationships

### 2.1. Categories to Products (`categories` $\rightarrow$ `products`)
- **Relationship Type:** $1:N$ (Hierarchical Classification).
- **Semantics:**
  - One category can contain **zero, one, or multiple** products.
  - Each product belongs to **exactly one** mandatory parent category.
- **Foreign Key Definition:**
  ```sql
  CONSTRAINT fk_products_category
      FOREIGN KEY (category_id) REFERENCES categories(category_id)
      ON UPDATE CASCADE ON DELETE RESTRICT
  ```
- **Integrity Rule & Rationale:**
  - `ON UPDATE CASCADE`: If an administrative primary key re-indexing occurs, child products automatically synchronize.
  - `ON DELETE RESTRICT`: Prevents accidental deletion of a category that currently holds active products. To delete a category, an administrator must first reassign or remove all its associated products.

---

### 2.2. Products to Price History (`products` $\rightarrow$ `price_history`)
- **Relationship Type:** $1:N$ (Time-Series Audit Trail).
- **Semantics:**
  - One product has **one or more** historical price observation records.
  - Each price history entry belongs strictly to **one** parent product.
- **Foreign Key Definition:**
  ```sql
  CONSTRAINT fk_price_history_product
      FOREIGN KEY (product_id) REFERENCES products(product_id)
      ON UPDATE CASCADE ON DELETE CASCADE
  ```
- **Integrity Rule & Rationale:**
  - `ON DELETE CASCADE`: If a product is permanently expunged from the catalog, its historical price logs are safely purged alongside it, preventing orphan audit rows.

---

### 2.3. Customers to Orders (`customers` $\rightarrow$ `orders`)
- **Relationship Type:** $1:N$ (Account Ownership).
- **Semantics:**
  - One customer may place **zero, one, or multiple** orders over their account lifetime.
  - Each order header is linked strictly to **one** purchasing customer.
- **Foreign Key Definition:**
  ```sql
  CONSTRAINT fk_orders_customer
      FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
      ON UPDATE CASCADE ON DELETE CASCADE
  ```
- **Integrity Rule & Rationale:**
  - Preserves user identity linkage and cascades deletion if a simulated customer profile is dropped.

---

### 2.4. Orders to Order Items (`orders` $\rightarrow$ `order_items`)
- **Relationship Type:** $1:N$ (Master-Detail Decomposition).
- **Semantics:**
  - One order header aggregates **one or more** ordered line items.
  - Each order line item belongs to **one** specific order header.
- **Foreign Key Definition:**
  ```sql
  CONSTRAINT fk_order_items_order
      FOREIGN KEY (order_id) REFERENCES orders(order_id)
      ON UPDATE CASCADE ON DELETE CASCADE
  ```
- **Integrity Rule & Rationale:**
  - `ON DELETE CASCADE`: Deleting an order header automatically removes all constituent line items, ensuring no orphan invoice lines remain in the database.

---

## 3. Many-to-Many ($M:N$) Relationships & Associative Tables

Relational database theory does not allow direct physical implementation of $M:N$ relationships due to data redundancy and non-atomic multivalued attributes. In ShopScope, all $M:N$ business relationships are decomposed using **associative junction tables**.

### 3.1. Orders $\longleftrightarrow$ Products via `order_items`
- **Conceptual Requirement:**
  - An order can contain multiple distinct products.
  - A product can appear across multiple distinct customer orders.
- **Relational Decomposition:**
  $$\text{orders} \xrightarrow{1:N} \textbf{order\_items} \xleftarrow{N:1} \text{products}$$
- **Foreign Keys:**
  1. `fk_order_items_order`: References `orders(order_id)` with `ON DELETE CASCADE`.
  2. `fk_order_items_product`: References `products(product_id)` with `ON DELETE RESTRICT`.
- **Critical DBMS Design Decision:**
  Why is `fk_order_items_product` set to `ON DELETE RESTRICT`?
  - If a vendor attempts to delete a product that has been previously ordered, the database **rejects the deletion**.
  - Deleting an ordered product would corrupt historical accounting records, tax audit trails, and customer receipts. The product must remain in the catalog or be marked inactive.

---

### 3.2. Customers $\longleftrightarrow$ Products via `cart_items`
- **Conceptual Requirement:**
  - A customer can add multiple products to their shopping cart.
  - A product can be added to the carts of multiple different customers simultaneously.
- **Relational Decomposition:**
  $$\text{customers} \xrightarrow{1:N} \textbf{cart\_items} \xleftarrow{N:1} \text{products}$$
- **Foreign Keys:**
  1. `fk_cart_items_customer`: References `customers(customer_id)` with `ON DELETE CASCADE`.
  2. `fk_cart_items_product`: References `products(product_id)` with `ON DELETE CASCADE`.
- **Integrity Constraints:**
  - Composite Unique Constraint: `CONSTRAINT uq_customer_product UNIQUE (customer_id, product_id)`.
  - **Rationale:** Ensures that if a user clicks "Add to Cart" for an item already in their cart, the application increments the `quantity` rather than inserting a duplicate row.

---

## 4. Referential Action Decision Matrix

| Child Table | Foreign Key Column | Referenced Parent | ON UPDATE | ON DELETE | Academic Rationale |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `products` | `category_id` | `categories(category_id)` | `CASCADE` | `RESTRICT` | Cannot delete category with active products |
| `price_history` | `product_id` | `products(product_id)` | `CASCADE` | `CASCADE` | Removing product purges its price log |
| `orders` | `customer_id` | `customers(customer_id)` | `CASCADE` | `CASCADE` | Removing simulated customer clears orders |
| `order_items` | `order_id` | `orders(order_id)` | `CASCADE` | `CASCADE` | Deleting order header removes invoice lines |
| `order_items` | `product_id` | `products(product_id)` | `CASCADE` | `RESTRICT` | **Protects financial audit; cannot delete purchased product** |
| `cart_items` | `customer_id` | `customers(customer_id)` | `CASCADE` | `CASCADE` | Deleting customer cleans up pending cart |
| `cart_items` | `product_id` | `products(product_id)` | `CASCADE` | `CASCADE` | Removing product drops it from pending carts |

---

## 5. Performance Optimization: Foreign Key Indexing

MySQL InnoDB automatically creates an index on foreign key columns if one does not already exist. In ShopScope, composite and single-column indices are explicitly created to optimize high-traffic join paths:

```sql
CREATE INDEX idx_products_category ON products(category_id);
CREATE INDEX idx_price_history_product_date ON price_history(product_id, changed_at);
CREATE INDEX idx_orders_customer_date ON orders(customer_id, order_date);
CREATE INDEX idx_order_items_order ON order_items(order_id);
CREATE INDEX idx_order_items_product ON order_items(product_id);
```

These indices reduce query search complexity from linear table scans ($O(N)$) to logarithmic B-Tree lookups ($O(\log N)$).
