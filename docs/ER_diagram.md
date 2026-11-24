# ShopScope: Entity-Relationship (ER) Documentation
## College DBMS Micro-Project Conceptual Design

---

## 1. Introduction to Conceptual Modeling

The Entity-Relationship (ER) model provides a high-level conceptual framework for modeling the data and business rules of **ShopScope – Smart E-commerce Product & Price Analytics System**. The system models a dynamic retail platform featuring multi-category product discovery, real-time historical price tracking, customer shopping sessions, and atomic order processing.

---

## 2. Mermaid ER Diagram

The following Mermaid diagram formally illustrates all 7 core entities, their primary/foreign key attributes, column types, and the structural cardinality constraints between them:

```mermaid
erDiagram
    CATEGORIES ||--o{ PRODUCTS : "classifies (1:N)"
    PRODUCTS ||--o{ PRICE_HISTORY : "tracks (1:N)"
    CUSTOMERS ||--o{ ORDERS : "places (1:N)"
    ORDERS ||--|{ ORDER_ITEMS : "contains (1:N)"
    PRODUCTS ||--o{ ORDER_ITEMS : "ordered_in (1:N)"
    CUSTOMERS ||--o{ CART_ITEMS : "holds (1:N)"
    PRODUCTS ||--o{ CART_ITEMS : "stored_in (1:N)"

    CATEGORIES {
        int category_id PK "Auto Increment"
        string name "Unique, NOT NULL"
        string slug "Unique, NOT NULL"
        text description "Nullable"
        datetime created_at "Default CURRENT_TIMESTAMP"
    }

    PRODUCTS {
        int product_id PK "Auto Increment"
        int category_id FK "References CATEGORIES"
        string title "NOT NULL"
        text description "Nullable"
        decimal current_price "NOT NULL, Check >= 0"
        int stock_quantity "NOT NULL, Check >= 0"
        string image_url "Nullable"
        decimal rating_rate "Check 0.00 to 5.00"
        int rating_count "Check >= 0"
        datetime created_at "Default CURRENT_TIMESTAMP"
        datetime updated_at "Auto-updated on modification"
    }

    PRICE_HISTORY {
        int history_id PK "Auto Increment"
        int product_id FK "References PRODUCTS"
        decimal old_price "NOT NULL"
        decimal new_price "NOT NULL"
        decimal price_change "Difference (new - old)"
        string change_reason "e.g. Initial Catalog / Market Adjustment"
        datetime changed_at "Timestamp of change"
    }

    CUSTOMERS {
        int customer_id PK "Auto Increment"
        string full_name "NOT NULL"
        string email "Unique, NOT NULL"
        string password_hash "scrypt hash"
        string phone "Nullable"
        text address "Nullable"
        string role "ENUM('customer', 'admin')"
        datetime created_at "Default CURRENT_TIMESTAMP"
    }

    ORDERS {
        int order_id PK "Auto Increment"
        int customer_id FK "References CUSTOMERS"
        datetime order_date "Default CURRENT_TIMESTAMP"
        decimal total_amount "Total sum of order items"
        string status "ENUM(PENDING, PROCESSING, SHIPPED, DELIVERED, CANCELLED)"
        text shipping_address "NOT NULL snapshot"
    }

    ORDER_ITEMS {
        int order_item_id PK "Auto Increment"
        int order_id FK "References ORDERS"
        int product_id FK "References PRODUCTS"
        int quantity "NOT NULL, Check > 0"
        decimal unit_price "Historical price snapshot"
        decimal subtotal "quantity * unit_price"
    }

    CART_ITEMS {
        int cart_id PK "Auto Increment"
        int customer_id FK "References CUSTOMERS"
        int product_id FK "References PRODUCTS"
        int quantity "NOT NULL, Check > 0"
        datetime added_at "Default CURRENT_TIMESTAMP"
    }
```

---

## 3. Entity Specification & Attribute Classification

### 3.1. Entity: `CATEGORIES`
- **Definition:** Represents logical product groupings (e.g., Electronics, Jewelery, Men's Clothing, Women's Clothing).
- **Attributes:**
  - `category_id` (Integer, Primary Key): Unique surrogate identifier.
  - `name` (String, Candidate Key): Human-readable category label (Unique).
  - `slug` (String, Candidate Key): URL-friendly lowercased slug (Unique).
  - `description` (Text): Descriptive overview.
  - `created_at` (Datetime): Audit timestamp of insertion.

### 3.2. Entity: `PRODUCTS`
- **Definition:** Physical retail catalog items offered for browsing, comparison, and ordering.
- **Attributes:**
  - `product_id` (Integer, Primary Key): Unique surrogate product identifier.
  - `category_id` (Integer, Foreign Key): Foreign key pointing to `categories(category_id)`.
  - `title` (String): Commercial product title.
  - `description` (Text): Detailed product specifications and overview.
  - `current_price` (Decimal 10,2): Present active retail price (enforced $\ge 0$).
  - `stock_quantity` (Integer): Available inventory units ($\ge 0$).
  - `image_url` (String): CDN/static web URL to the product image asset.
  - `rating_rate` (Decimal 3,2): Average consumer review score on a 0.00 to 5.00 scale.
  - `rating_count` (Integer): Total number of customer reviews submitted.
  - `created_at` / `updated_at` (Datetime): Automatic row lifecycle timestamps.

### 3.3. Entity: `PRICE_HISTORY`
- **Definition:** Immutable time-series audit trail of all price adjustments, triggered automatically by catalog updates or manual administrative revisions.
- **Attributes:**
  - `history_id` (Integer, Primary Key): Surrogate entry identifier.
  - `product_id` (Integer, Foreign Key): References `products(product_id)`.
  - `old_price` (Decimal 10,2): Price immediately preceding the revision.
  - `new_price` (Decimal 10,2): Price applied after the revision.
  - `price_change` (Decimal 10,2): Absolute delta ($\text{new\_price} - \text{old\_price}$).
  - `change_reason` (String): Audit reason (e.g., `'Initial Catalog Listing'`, `'Simulated Manual Revision'`).
  - `changed_at` (Datetime): Wall-clock timestamp when the trigger executed.

### 3.4. Entity: `CUSTOMERS`
- **Definition:** Registered platform users, including standard buyers and privileged system administrators.
- **Attributes:**
  - `customer_id` (Integer, Primary Key): Unique customer account identifier.
  - `full_name` (String): Legal user name.
  - `email` (String, Candidate Key): RFC-compliant email address (Unique).
  - `password_hash` (String): Cryptographic `scrypt` hash string. Plaintext passwords are never stored.
  - `phone` (String): Contact phone number.
  - `address` (Text): Default registered billing/mailing address.
  - `role` (Enum): Authorization role: `'customer'` or `'admin'`.
  - `created_at` (Datetime): Registration timestamp.

### 3.5. Entity: `ORDERS`
- **Definition:** Purchase contracts executed by customers, recording fulfillment lifecycle state and immutable shipping records.
- **Attributes:**
  - `order_id` (Integer, Primary Key): Order tracking number.
  - `customer_id` (Integer, Foreign Key): References `customers(customer_id)`.
  - `order_date` (Datetime): Timestamp of checkout submission.
  - `total_amount` (Decimal 10,2): Gross monetary order sum.
  - `status` (Enum): Fulfillment state (`PENDING`, `PROCESSING`, `SHIPPED`, `DELIVERED`, `CANCELLED`).
  - `shipping_address` (Text): Snapshot of shipping destination at the instant of order creation.

### 3.6. Entity: `ORDER_ITEMS`
- **Definition:** Line items comprising an order. Acts as a normalized associative junction table between `orders` and `products`.
- **Attributes:**
  - `order_item_id` (Integer, Primary Key): Unique line-item ID.
  - `order_id` (Integer, Foreign Key): References `orders(order_id)`.
  - `product_id` (Integer, Foreign Key): References `products(product_id)`.
  - `quantity` (Integer): Count of purchased units ($> 0$).
  - `unit_price` (Decimal 10,2): Point-in-time unit price snapshot at time of checkout.
  - `subtotal` (Decimal 10,2): Extended item cost ($\text{quantity} \times \text{unit\_price}$).

### 3.7. Entity: `CART_ITEMS`
- **Definition:** Ephemeral shopping cart entries holding pending selections prior to transactional checkout.
- **Attributes:**
  - `cart_id` (Integer, Primary Key): Unique cart entry identifier.
  - `customer_id` (Integer, Foreign Key): References `customers(customer_id)`.
  - `product_id` (Integer, Foreign Key): References `products(product_id)`.
  - `quantity` (Integer): Selected purchase quantity ($> 0$).
  - `added_at` (Datetime): Timestamp of cart addition.
  - **Constraint:** Unique composite constraint on `(customer_id, product_id)` ensures a product appears only once per customer cart.

---

## 4. Cardinality Ratios & Participation Constraints

| Relationship | Type | Cardinality | Parent Entity Participation | Child Entity Participation | Business Rule & Referential Action |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **CATEGORIES &rarr; PRODUCTS** | Identifying | $1:N$ | Partial (category can have 0 products initially) | Total (product MUST belong to exactly 1 category) | `ON UPDATE CASCADE ON DELETE RESTRICT` (cannot delete category with active products) |
| **PRODUCTS &rarr; PRICE_HISTORY** | Non-identifying | $1:N$ | Total (every product gets baseline history on creation) | Total (price history row MUST reference a product) | `ON UPDATE CASCADE ON DELETE CASCADE` (deleting product removes price audit) |
| **CUSTOMERS &rarr; ORDERS** | Identifying | $1:N$ | Partial (new customer may have 0 orders) | Total (order MUST reference a registered customer) | `ON UPDATE CASCADE ON DELETE CASCADE` |
| **ORDERS &rarr; ORDER_ITEMS** | Identifying | $1:N$ | Total (order MUST contain at least 1 order item) | Total (item line MUST belong to an order) | `ON UPDATE CASCADE ON DELETE CASCADE` (deleting order deletes its items) |
| **PRODUCTS &rarr; ORDER_ITEMS** | Associative | $1:N$ | Partial (unpurchased product has 0 order items) | Total (order item MUST point to a valid catalog product) | `ON UPDATE CASCADE ON DELETE RESTRICT` (cannot delete product that has historical orders) |
| **CUSTOMERS &rarr; CART_ITEMS** | Junction | $1:N$ | Partial (customer cart may be empty) | Total (cart row MUST belong to a customer) | `ON UPDATE CASCADE ON DELETE CASCADE` |
| **PRODUCTS &rarr; CART_ITEMS** | Junction | $1:N$ | Partial (product not in cart) | Total (cart entry MUST point to a valid product) | `ON UPDATE CASCADE ON DELETE CASCADE` |

---

## 5. Modeling Decisions & DBMS Integrity Rationales

1. **Point-in-Time Historical Price Snapshots in `order_items`:**
   - A critical relational design decision is storing `unit_price` explicitly in `order_items`.
   - *Rationale:* If `order_items` only joined against `products.current_price`, any future price change to a product would corrupt the historical accounting and revenue audit of previously placed orders. Decoupling unit price preserves immutable commercial history.

2. **Decoupled Cart vs. Persistent Order Entities:**
   - Active user carts reside in `cart_items`, while completed purchases reside in `orders` and `order_items`.
   - *Rationale:* Cart items are mutable, volatile, and frequently updated. Orders are contractual, immutable records subject to strict transactional integrity and fulfillment status progression.

3. **Domain & Check Constraints:**
   - MySQL `CHECK` constraints are explicitly enforced on monetary values (`current_price >= 0`, `unit_price >= 0`, `quantity > 0`, `stock_quantity >= 0`).
   - *Rationale:* Protects database integrity against negative prices or invalid cart additions directly at the engine level.
