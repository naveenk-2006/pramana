SELECT shipment_id, hub, service, weight_kg, booked_at, run_id
FROM raw_shipments
WHERE run_id = '{{ run_id }}'
