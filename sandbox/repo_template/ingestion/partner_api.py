"""Rates and customs status from the partner API."""
import math
from ingestion.common import config, http, warehouse


def load(resource, run_id, total_rows):
    cfg = config("jobs.yaml")[f"ingest_{resource}"]
    pages = math.ceil(total_rows / cfg["page_size"])
    for page in range(1, pages + 1):
        r = http.get(f"/v2/{resource}", params={"page": page, "size": cfg["page_size"]})
        r.raise_for_status()
        warehouse.append(f"raw_{resource}", r.json(), run_id=run_id)
