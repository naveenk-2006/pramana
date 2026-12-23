-- one row per scan that belongs to a known shipment
SELECT s.scan_id, s.shipment_id, s.hub, s.status, s.scanned_at, p.service, s.run_id
FROM stg_scans s
JOIN raw_shipments_index p ON s.shipment_id = p.shipment_id
WHERE s.run_id = '{{ run_id }}'
