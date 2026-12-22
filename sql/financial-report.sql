-- One row per sale; aggregate costs and fees separately to avoid multiplying either.
WITH costs AS (
    SELECT sale_id, SUM(qty * unit_cost_kop) AS cogs
    FROM allocation GROUP BY sale_id
), fees AS (
    SELECT sale_id, SUM(amount_kop) AS expenses
    FROM expense GROUP BY sale_id
)
SELECT s.id, s.day, l.product_id, a.marketplace_id, s.qty,
       s.qty * s.unit_price_kop AS revenue,
       COALESCE(c.cogs, 0) AS cogs, COALESCE(f.expenses, 0) AS expenses,
       s.qty * s.unit_price_kop - COALESCE(c.cogs, 0) - COALESCE(f.expenses, 0) AS profit
FROM sale s
JOIN listing l ON l.id = s.listing_id
JOIN account a ON a.id = l.account_id
LEFT JOIN costs c ON c.sale_id = s.id
LEFT JOIN fees f ON f.sale_id = s.id
WHERE a.dataset_id = %(dataset)s AND s.day BETWEEN %(start)s AND %(end)s;
