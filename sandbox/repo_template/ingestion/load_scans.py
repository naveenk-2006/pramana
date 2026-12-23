"""Load handheld scan files. Each hub drops a file in gs://parcel-landing."""
from ingestion.common import gcs, warehouse, with_retry


@with_retry(attempts=3)
def load(feed, run_id, window):
    rows = gcs.read_json(f"gs://parcel-landing/scans/{feed}/{window}.json")
    warehouse.execute("DELETE FROM raw_scans WHERE run_id = ? AND feed = ?", run_id, feed)
    warehouse.append("raw_scans", rows, run_id=run_id, feed=feed)
