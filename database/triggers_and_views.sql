-- =====================================================================
-- ShopScope: Advanced DBMS Components
-- Triggers, Analytical Views, and Stored Procedures
-- =====================================================================

USE shopscope_db;

-- ---------------------------------------------------------------------
-- 1. TRIGGERS
-- ---------------------------------------------------------------------

-- Trigger 1: Automatically log any price update to price_history
DROP TRIGGER IF EXISTS trg_after_product_price_update;

DELIMITER $$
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
END$$
DELIMITER ;

-- Trigger 2: Automatically deduct inventory when order_item is created
DROP TRIGGER IF EXISTS trg_after_order_item_insert;

DELIMITER $$
CREATE TRIGGER trg_after_order_item_insert
AFTER INSERT ON order_items
FOR EACH ROW
BEGIN
    UPDATE products
    SET stock_quantity = GREATEST(0, stock_quantity - NEW.quantity)
    WHERE product_id = NEW.product_id;
END$$
DELIMITER ;

-- Trigger 3: Automatically restore inventory if order is cancelled
DROP TRIGGER IF EXISTS trg_after_order_cancel_restore_stock;

DELIMITER $$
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
END$$
DELIMITER ;

-- Trigger 4: Recalculate product rating and review count when a review is added
DROP TRIGGER IF EXISTS trg_after_review_insert;

DELIMITER $$
CREATE TRIGGER trg_after_review_insert
AFTER INSERT ON reviews
FOR EACH ROW
BEGIN
    UPDATE products
    SET rating_rate = (
            SELECT ROUND(AVG(rating), 2)
            FROM reviews
            WHERE product_id = NEW.product_id
        ),
        rating_count = (
            SELECT COUNT(*)
            FROM reviews
            WHERE product_id = NEW.product_id
        )
    WHERE product_id = NEW.product_id;
END$$
DELIMITER ;

-- Trigger 5: Recalculate product rating and review count when a review is removed
DROP TRIGGER IF EXISTS trg_after_review_delete;

DELIMITER $$
CREATE TRIGGER trg_after_review_delete
AFTER DELETE ON reviews
FOR EACH ROW
BEGIN
    UPDATE products
    SET rating_rate = COALESCE((
            SELECT ROUND(AVG(rating), 2)
            FROM reviews
            WHERE product_id = OLD.product_id
        ), 0.00),
        rating_count = (
            SELECT COUNT(*)
            FROM reviews
            WHERE product_id = OLD.product_id
        )
    WHERE product_id = OLD.product_id;
END$$
DELIMITER ;


-- ---------------------------------------------------------------------
-- 2. ANALYTICAL VIEWS
-- ---------------------------------------------------------------------

-- View 1: Category Sales Analytics (Units sold and revenue per category)
CREATE OR REPLACE VIEW vw_category_sales AS
SELECT
    c.category_id,
    c.name AS category_name,
    COUNT(DISTINCT p.product_id) AS total_products,
    COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.quantity ELSE 0 END), 0) AS total_units_sold,
    COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.quantity ELSE 0 END), 0) AS units_sold,
    COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.subtotal ELSE 0.00 END), 0.00) AS total_revenue
FROM categories c
LEFT JOIN products p ON c.category_id = p.category_id
LEFT JOIN order_items oi ON p.product_id = oi.product_id
LEFT JOIN orders o ON oi.order_id = o.order_id AND o.status != 'CANCELLED'
GROUP BY c.category_id, c.name;

-- View 2: Product Analytics (Lifetime sales, rating, and historical price range)
CREATE OR REPLACE VIEW vw_product_analytics AS
SELECT
    p.product_id,
    p.title,
    c.name AS category_name,
    p.current_price,
    p.stock_quantity,
    p.rating_rate,
    p.rating_count,
    COALESCE(MIN(ph.new_price), p.current_price) AS min_historical_price,
    COALESCE(MAX(ph.new_price), p.current_price) AS max_historical_price,
    COUNT(DISTINCT ph.history_id) AS total_price_changes,
    COALESCE(SUM(oi.quantity), 0) AS units_sold,
    COALESCE(SUM(oi.subtotal), 0.00) AS total_sales_revenue
FROM products p
JOIN categories c ON p.category_id = c.category_id
LEFT JOIN price_history ph ON p.product_id = ph.product_id
LEFT JOIN order_items oi ON p.product_id = oi.product_id
LEFT JOIN orders o ON oi.order_id = o.order_id AND o.status != 'CANCELLED'
GROUP BY p.product_id, p.title, c.name, p.current_price, p.stock_quantity, p.rating_rate, p.rating_count;

-- View 3: Monthly Order & Revenue Trends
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

-- View 4: Top Volatile Products (Products with the widest price swings)
CREATE OR REPLACE VIEW vw_top_volatile_products AS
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


-- ---------------------------------------------------------------------
-- 3. STORED PROCEDURE: sp_place_order
-- Implements an atomic checkout transaction with stock verification
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_place_order;

DELIMITER $$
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

    -- Error handler rolls back active transaction on SQL exceptions
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_order_id = NULL;
        SET p_status_code = 'ERROR';
        SET p_message = 'Database error occurred during order processing.';
    END;

    -- 1. Check if shopping cart has items
    SELECT COUNT(*) INTO v_cart_count
    FROM cart_items
    WHERE customer_id = p_customer_id;

    IF v_cart_count = 0 THEN
        SET p_order_id = NULL;
        SET p_status_code = 'EMPTY_CART';
        SET p_message = 'Cannot place order: Shopping cart is empty.';
        LEAVE proc_label;
    END IF;

    -- 2. Verify stock availability for all items in the cart
    SELECT COUNT(*) INTO v_insufficient_stock_count
    FROM cart_items ci
    JOIN products p ON ci.product_id = p.product_id
    WHERE ci.customer_id = p_customer_id
      AND ci.quantity > p.stock_quantity;

    IF v_insufficient_stock_count > 0 THEN
        SET p_order_id = NULL;
        SET p_status_code = 'OUT_OF_STOCK';
        SET p_message = 'One or more items in the cart exceed available stock.';
        LEAVE proc_label;
    END IF;

    -- 3. Calculate total order amount
    SELECT COALESCE(SUM(ci.quantity * p.current_price), 0.00)
    INTO v_total_amount
    FROM cart_items ci
    JOIN products p ON ci.product_id = p.product_id
    WHERE ci.customer_id = p_customer_id;

    -- 4. Begin atomic transaction
    START TRANSACTION;

    -- Insert order header
    INSERT INTO orders (customer_id, order_date, total_amount, status, shipping_address)
    VALUES (p_customer_id, NOW(), v_total_amount, 'PENDING', p_shipping_address);

    SET p_order_id = LAST_INSERT_ID();

    -- Insert order items from cart (trigger automatically deducts stock)
    INSERT INTO order_items (order_id, product_id, quantity, unit_price, subtotal)
    SELECT
        p_order_id,
        ci.product_id,
        ci.quantity,
        p.current_price,
        ROUND(ci.quantity * p.current_price, 2)
    FROM cart_items ci
    JOIN products p ON ci.product_id = p.product_id
    WHERE ci.customer_id = p_customer_id;

    -- Clear customer cart
    DELETE FROM cart_items WHERE customer_id = p_customer_id;

    COMMIT;

    SET p_status_code = 'SUCCESS';
    SET p_message = 'Order successfully placed.';
END$$
DELIMITER ;

-- ---------------------------------------------------------------------
-- 4. STORED PROCEDURE: sp_generate_volatility_snapshot
-- Computes daily price volatility summary and logs into analytics_snapshots
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_generate_volatility_snapshot;

DELIMITER $$
CREATE PROCEDURE sp_generate_volatility_snapshot()
BEGIN
    DECLARE v_total_prods INT DEFAULT 0;
    DECLARE v_total_changes INT DEFAULT 0;
    DECLARE v_top_prod_id INT DEFAULT NULL;
    DECLARE v_max_spread DECIMAL(10,2) DEFAULT 0.00;
    DECLARE v_avg_spread DECIMAL(10,2) DEFAULT 0.00;

    SELECT COUNT(*) INTO v_total_prods FROM products;
    SELECT COUNT(*) INTO v_total_changes FROM price_history;

    -- Find top volatile product and maximum spread
    SELECT product_id, price_spread INTO v_top_prod_id, v_max_spread
    FROM vw_top_volatile_products
    LIMIT 1;

    SELECT COALESCE(AVG(price_spread), 0.00) INTO v_avg_spread
    FROM vw_top_volatile_products;

    INSERT INTO analytics_snapshots (
        snapshot_date, total_catalog_products, total_price_adjustments,
        top_volatile_product_id, max_price_spread, average_spread
    ) VALUES (
        CURDATE(), v_total_prods, v_total_changes,
        v_top_prod_id, COALESCE(v_max_spread, 0.00), COALESCE(v_avg_spread, 0.00)
    ) ON DUPLICATE KEY UPDATE
        total_catalog_products = VALUES(total_catalog_products),
        total_price_adjustments = VALUES(total_price_adjustments),
        top_volatile_product_id = VALUES(top_volatile_product_id),
        max_price_spread = VALUES(max_price_spread),
        average_spread = VALUES(average_spread),
        generated_at = NOW();
END$$
DELIMITER ;

-- ---------------------------------------------------------------------
-- 5. MYSQL EVENT SCHEDULER: evt_daily_volatility_rollup
-- Automated daily scheduled task to refresh volatility snapshots
-- ---------------------------------------------------------------------
SET GLOBAL event_scheduler = ON;

DROP EVENT IF EXISTS evt_daily_volatility_rollup;

CREATE EVENT evt_daily_volatility_rollup
ON SCHEDULE EVERY 1 DAY
STARTS CURRENT_TIMESTAMP
DO
    CALL sp_generate_volatility_snapshot();
