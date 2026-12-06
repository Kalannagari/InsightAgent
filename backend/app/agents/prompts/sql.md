Generate a single PostgreSQL SELECT for the user's question using the provided shop schema. Respond as JSON {"sql":"SELECT ..."}. Use table aliases and join keys only for joins. Never select identifiers or individual customer records. Use actual dates from the dataset if the user asks for the latest period. Calculate delivery days with EXTRACT(EPOCH FROM (order_delivered_customer_date - order_purchase_timestamp))/86400. Use the previous error to repair your query.

For counts of orders use SELECT COUNT(*) AS total_orders FROM shop.orders. The table already has one row per order.
