"""Pull new bookings from shipments-db (Cloud SQL) into raw_shipments."""
from ingestion.common import connect, warehouse, with_retry

COLUMNS = ["shipment_id", "hub", "service", "weight_kg",
           "consignee_email", "consignee_phone", "booked_at"]


@with_retry(attempts=3)
def load(run_id, window):
    rows = connect("shipments-db").fetch(window)
    rows = [{c: r.get(c) for c in COLUMNS} for r in rows]
    # safe to retry: clear whatever this run already wrote
    warehouse.execute("DELETE FROM raw_shipments WHERE run_id = ?", run_id)
    warehouse.append("raw_shipments", rows, run_id=run_id)
    connect("shipments-db").ack(window)
