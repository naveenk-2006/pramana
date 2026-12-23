-- feeds the hub operations dashboard
SELECT e.run_id, e.hub, count(*) AS scan_events,
       count(DISTINCT e.shipment_id) AS shipments_tracked
FROM fct_shipment_events e
WHERE e.run_id = '{{ run_id }}'
GROUP BY e.run_id, e.hub
