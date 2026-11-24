# ShopScope: Database Normalization Analysis (1NF, 2NF, 3NF & BCNF)
## Academic Rigor & Formal Functional Dependency Analysis

---

## 1. Overview of Relational Normalization

Database Normalization is the systematic mathematical process of organizing attributes and relations to minimize data redundancy and prevent data modification anomalies (Insertion, Update, and Deletion anomalies) while preserving data integrity and functional dependencies.

In **ShopScope**, the relational database is designed from first principles to strictly adhere to **Third Normal Form (3NF)** and **Boyce-Codd Normal Form (BCNF)** across all entity collections.

---

## 2. The Unnormalized State (UNF) & Modification Anomalies

Consider a hypothetical flat, unnormalized spreadsheet record representing an e-commerce order:

$$\text{UNF\_ORDERS}(\text{OrderID}, \text{OrderDate}, \text{CustName}, \text{CustEmail}, \text{CustAddress}, \text{ProductID}, \text{ProdTitle}, \text{CategoryName}, \text{CategoryDesc}, \text{UnitPrice}, \text{Quantity})$$

### Anomalies Manifested in UNF:
1. **Insertion Anomaly:**
   - A new category (e.g., "Home Appliances") or a new product cannot be recorded in the system until a customer places an order containing that product, because `OrderID` is part of the primary identification.
2. **Update Anomaly:**
   - If the price of product `#10` changes, or if a customer updates their email address, hundreds of redundant rows in the order table must be updated. Any partial update leaves the database in an inconsistent state.
3. **Deletion Anomaly:**
   - If an order is canceled and its record deleted, all information regarding that customer or the associated product catalog details may be permanently eradicated from the system.

---

## 3. First Normal Form (1NF)

### 3.1. Formal Definition
A relation $R$ is in **First Normal Form (1NF)** if and only if:
1. Every attribute domain contains only **atomic (indivisible)** values.
2. There are no repeating groups, composite attributes, or multivalued arrays within a single row.
3. Each record possesses a designated unique primary key.

### 3.2. Application in ShopScope
- In the initial raw JSON payload received from the Fake Store API, the `rating` attribute was structured as a composite object:
  ```json
  "rating": { "rate": 3.9, "count": 120 }
  ```
- **1NF Decomposition:**
  In the `products` table, the nested object was decomposed into discrete atomic scalar columns:
  - `rating_rate DECIMAL(3, 2)` (atomic scalar value)
  - `rating_count INT` (atomic integer count)
- Similarly, comma-separated lists of ordered items are never stored in a single `orders.item_list` column. Instead, each ordered item occupies an individual row within the relational junction table `order_items`.

---

## 4. Second Normal Form (2NF)

### 4.1. Formal Definition
A relation $R$ is in **Second Normal Form (2NF)** if and only if:
1. $R$ is already in **1NF**.
2. Every non-prime attribute is **fully functionally dependent** on the entire primary key, meaning there are **no partial dependencies** on any subset of a composite candidate key.

### 4.2. Functional Dependency Analysis & Decomposition
Consider the intermediate order-line relationship with a composite key $(\text{order\_id}, \text{product\_id})$:

$$\text{ORDER\_DETAILS}(\underline{\text{order\_id}}, \underline{\text{product\_id}}, \text{product\_title}, \text{category\_id}, \text{unit\_price}, \text{quantity}, \text{order\_date})$$

#### Functional Dependencies:
- $FD_1: \{\text{order\_id}, \text{product\_id}\} \rightarrow \{\text{quantity}, \text{unit\_price}\}$ (Full dependency on the whole key)
- $FD_2: \{\text{order\_id}\} \rightarrow \{\text{order\_date}\}$ (**Partial Dependency** — depends only on `order_id`)
- $FD_3: \{\text{product\_id}\} \rightarrow \{\text{product\_title}, \text{category\_id}\}$ (**Partial Dependency** — depends only on `product_id`)

#### 2NF Decomposition:
To achieve 2NF, we split the relation to eliminate partial dependencies:
1. $\textbf{orders}(\underline{\text{order\_id}}, \text{customer\_id}, \text{order\_date}, \text{total\_amount}, \text{status}, \text{shipping\_address})$
   - All non-prime attributes depend solely on `order_id`.
2. $\textbf{products}(\underline{\text{product\_id}}, \text{category\_id}, \text{title}, \text{description}, \text{current\_price}, \dots)$
   - Product metadata depends solely on `product_id`.
3. $\textbf{order\_items}(\underline{\text{order\_item\_id}}, \textit{order\_id}, \textit{product\_id}, \text{quantity}, \text{unit\_price}, \text{subtotal})$
   - Each line item depends entirely on `order_item_id` (surrogate PK) and relates the specific order to the product.

---

## 5. Third Normal Form (3NF)

### 5.1. Formal Definition
A relation $R$ is in **Third Normal Form (3NF)** if and only if:
1. $R$ is in **2NF**.
2. There are **no transitive dependencies**; that is, no non-prime attribute is functionally dependent on another non-prime attribute.
   - Formally: For every non-trivial functional dependency $X \rightarrow Y$, either $X$ is a superkey, or $Y$ is a prime attribute (part of a candidate key).

### 5.2. Eliminating Transitive Dependencies in ShopScope

#### Case A: Product Category Segregation
Suppose product category names and descriptions were embedded directly in the `products` table:
$$\text{PRODUCTS}(\underline{\text{product\_id}}, \text{title}, \text{current\_price}, \text{category\_id}, \text{category\_name}, \text{category\_description})$$

- Functional Dependencies:
  - $FD_A: \text{product\_id} \rightarrow \text{category\_id}$
  - $FD_B: \text{category\_id} \rightarrow \{\text{category\_name}, \text{category\_description}\}$
- **Transitive Dependency:**
  $$\text{product\_id} \rightarrow \text{category\_id} \rightarrow \text{category\_name}$$
- **Resulting Anomalies:**
  - Redundant storage of `category_name` and `category_description` for all 20 products.
  - If a category description changes, multiple product rows must be altered.
- **3NF Resolution:**
  Extract `categories` into an independent relation:
  $$\textbf{categories}(\underline{\text{category\_id}}, \text{name}^*, \text{slug}^*, \text{description}, \text{created\_at})$$
  $$\textbf{products}(\underline{\text{product\_id}}, \textit{category\_id}, \text{title}, \text{current\_price}, \dots)$$
  Now, $\text{category\_id}$ is a foreign key, and $FD_B$ is maintained inside `categories` where `category_id` is the superkey.

#### Case B: Price Audit Segregation
Rather than storing `previous_price`, `price_change_date`, and `change_reason` inside `products` (which would support only one prior price change and create update anomalies), price changes are moved to a dedicated time-series entity:
$$\textbf{price_history}(\underline{\text{history\_id}}, \textit{product\_id}, \text{old\_price}, \text{new\_price}, \text{price\_change}, \text{change\_reason}, \text{changed\_at})$$

---

## 6. Boyce-Codd Normal Form (BCNF) Verification

A relation $R$ is in **Boyce-Codd Normal Form (BCNF)** if and only if for every non-trivial functional dependency $X \rightarrow Y$, $X$ is a **superkey**.

Evaluating all 7 ShopScope relations:
1. `categories`: Determinants are `category_id`, `name`, and `slug`. All three are candidate keys (superkeys). $\therefore$ **BCNF**.
2. `products`: Determinant is `product_id`, which is the primary key (superkey). $\therefore$ **BCNF**.
3. `price_history`: Determinant is `history_id` (superkey). $\therefore$ **BCNF**.
4. `customers`: Determinants are `customer_id` and `email`. Both are candidate keys (superkeys). $\therefore$ **BCNF**.
5. `orders`: Determinant is `order_id` (superkey). $\therefore$ **BCNF**.
6. `order_items`: Determinant is `order_item_id` (superkey). $\therefore$ **BCNF**.
7. `cart_items`: Determinants are `cart_id` and `(customer_id, product_id)`. Both are candidate keys. $\therefore$ **BCNF**.

**Conclusion:** All relations in the ShopScope database satisfy both 3NF and BCNF requirements.

---

## 7. Summary of Normalization Progress

| Stage | Form Target | Violation Removed | Resulting Benefit in ShopScope |
| :--- | :---: | :--- | :--- |
| **UNF &rarr; 1NF** | First Normal Form | Multi-valued and nested attributes (`rating: {rate, count}`) | Atomic columns, predictable data types, efficient B-tree indexation. |
| **1NF &rarr; 2NF** | Second Normal Form | Partial key dependencies in composite order and cart records | Orders decoupled from line items; customer and product attributes isolated. |
| **2NF &rarr; 3NF** | Third Normal Form | Transitive dependencies ($\text{product\_id} \rightarrow \text{category\_id} \rightarrow \text{category\_name}$) | Category taxonomies centralized; zero redundant text storage. |
| **3NF &rarr; BCNF** | Boyce-Codd Form | Every functional determinant is guaranteed to be a superkey | Guarantees zero functional dependency overlap or residual redundancy. |
