SELECT run_id, hub, count(*) AS billed_shipments, sum(revenue_inr) AS revenue_inr
FROM fct_revenue
WHERE run_id = '{{ run_id }}'
GROUP BY run_id, hub
