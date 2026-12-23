SELECT p.shipment_id, p.hub, p.service, p.weight_kg,
       p.weight_kg * r.inr_per_kg AS revenue_inr, p.run_id
FROM stg_shipments p
JOIN raw_rates r
  ON r.service = p.service
 AND r.zone = p.hub
 AND r.run_id = p.run_id
WHERE p.run_id = '{{ run_id }}'
