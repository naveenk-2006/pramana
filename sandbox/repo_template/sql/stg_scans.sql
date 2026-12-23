-- clean scan events for one run, test scans removed
-- status can be null: old handheld scanners do not send it
SELECT scan_id, shipment_id, hub, status, scanned_at, feed, run_id
FROM raw_scans
WHERE run_id = '{{ run_id }}'
  AND (status IS NULL OR status <> 'TEST')
