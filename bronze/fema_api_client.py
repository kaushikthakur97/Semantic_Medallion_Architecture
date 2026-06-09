"""
=============================================================================
BRONZE LAYER — FEMA OpenFEMA API Client (Generic Ingestion Framework)
=============================================================================

A robust, paginated, fault-tolerant client for the FEMA OpenFEMA REST API.
Handles:
  - OData-style $top/$skip pagination with checkpointing
  - Exponential backoff on rate limits
  - Batch tracking for idempotent ingestion
  - Response hash for deduplication
  - Both local (JSON/Delta) and Databricks (Delta Table) output

Semantic Web Context:
  Raw data is ingested as-is — this is the BRONZE LAYER in the Semantical
  Medallion Architecture. No transformations. No business logic. The data
  is assigned a prov:wasGeneratedBy provenance record linking to the API call.
=============================================================================
"""

import json
import time
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Dict, Any, Optional, Callable
from uuid import uuid4

import requests
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import config

console = Console()


class FemaAPIClient:
    """
    Generic, paginated FEMA OpenFEMA API client.

    Usage:
        client = FemaAPIClient("claims")
        for batch in client.stream_batches():
            write_to_delta(batch)
    """

    def __init__(self, dataset_key: str):
        """
        Initialize for a specific dataset.

        Args:
            dataset_key: One of 'claims', 'policies', 'multi_loss', 'communities'
        """
        if dataset_key not in config.fema.datasets:
            raise ValueError(f"Unknown dataset '{dataset_key}'. Valid: {list(config.fema.datasets.keys())}")

        self.dataset_key = dataset_key
        self.endpoint = config.fema.datasets[dataset_key]
        self.base_url = config.fema.base_url
        self.full_url = f"{self.base_url}{self.endpoint}"
        self.batch_id = str(uuid4())
        self.ingestion_ts = datetime.now(timezone.utc)

        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json",
            "User-Agent": f"SemanticMedallion/1.0 (Insurance Analytics Platform; {dataset_key})"
        })

        # Pagination state
        self.page_size = config.fema.page_size
        self.records_fetched = 0
        self.api_calls_made = 0
        self.checkpoint: Optional[int] = None  # $skip value for resume

    def stream_batches(self, progress_callback: Optional[Callable] = None) -> Iterator[list]:
        """
        Stream all records from the FEMA API in page-size batches.

        Handles:
          - Pagination via $top/$skip OData parameters
          - Exponential backoff on HTTP errors
          - Checkpoint tracking for resume capability

        Yields:
            List of raw record dicts (one page worth)
        """
        skip = self.checkpoint or 0
        more_data = True

        while more_data:
            params = {
                "$top": self.page_size,
                "$skip": skip,
            }

            batch = self._fetch_with_retry(params)
            self.api_calls_made += 1

            if not batch:
                more_data = False
                break

            self.records_fetched += len(batch)
            self.checkpoint = skip + len(batch)
            skip += len(batch)

            yield batch

            # If we got fewer records than requested, we're at the end
            if len(batch) < self.page_size:
                more_data = False

            if progress_callback:
                progress_callback(self.records_fetched)

        console.print(f"\n[green][OK] {self.dataset_key}:[/green] "
                      f"{self.records_fetched:,} records in {self.api_calls_made} API calls")

    def _fetch_with_retry(self, params: Dict) -> list:
        """Fetch a single page with exponential backoff retry logic."""
        for attempt in range(config.fema.max_retries):
            try:
                resp = self.session.get(
                    self.full_url,
                    params=params,
                    timeout=config.fema.timeout_seconds
                )
                resp.raise_for_status()
                data = resp.json()

                # FEMA wraps results differently depending on the endpoint.
                # The data array is typically under a key matching the entity name,
                # or directly as a top-level array.
                if isinstance(data, list):
                    return data
                elif isinstance(data, dict):
                    # Try to find the array value
                    for key, value in data.items():
                        if isinstance(value, list):
                            return value
                    # If no array found, return empty
                    console.print(f"  [yellow][WARN] Unexpected response format: keys={list(data.keys())}[/yellow]")
                    return []
                else:
                    return []

            except requests.HTTPError as e:
                status = e.response.status_code if e.response else None
                if status == 429:  # Rate limited
                    wait = config.fema.backoff_factor ** (attempt + 1)
                    console.print(f"  [yellow][WARN] Rate limited (attempt {attempt + 1}). Waiting {wait}s...[/yellow]")
                    time.sleep(wait)
                elif status and status >= 500:  # Server error
                    wait = config.fema.backoff_factor ** attempt
                    time.sleep(wait)
                elif attempt == config.fema.max_retries - 1:
                    raise
                else:
                    raise

            except (requests.ConnectionError, requests.Timeout) as e:
                if attempt == config.fema.max_retries - 1:
                    raise
                wait = config.fema.backoff_factor ** attempt
                console.print(f"  [yellow][WARN] Connection error: {e}. Retrying in {wait}s...[/yellow]")
                time.sleep(wait)

        return []

    def get_metadata_envelope(self) -> Dict[str, Any]:
        """
        Generate the Bronze-layer metadata envelope that wraps every ingested record.

        This provides full data lineage and provenance, following the
        W3C PROV (Provenance) ontology pattern:
          - prov:generatedAtTime -> _ingestion_timestamp
          - prov:wasGeneratedBy -> _batch_id
          - prov:wasDerivedFrom -> _source_url
        """
        return {
            "_ingestion_timestamp": self.ingestion_ts.isoformat(),
            "_batch_id": self.batch_id,
            "_source_url": self.full_url,
            "_source_system": "FEMA OpenFEMA API",
            "_dataset_name": self.dataset_key,
        }

    def hash_record(self, record: Dict) -> str:
        """Generate a content hash for deduplication."""
        canonical = json.dumps(record, sort_keys=True, default=str)
        return hashlib.sha256(canonical.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Convenience Functions
# ---------------------------------------------------------------------------
def ingest_all_datasets(output_dir: Optional[Path] = None) -> Dict[str, int]:
    """
    Ingest all configured FEMA datasets into Bronze layer.

    Returns:
        Dict mapping dataset_key -> record_count
    """
    output_dir = output_dir or config.BRONZE_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    results = {}
    for dataset_key in config.fema.datasets:
        console.print(f"\n[bold]Ingesting: {dataset_key}[/bold]")
        client = FemaAPIClient(dataset_key)

        all_records = []
        for batch in client.stream_batches():
            all_records.extend(batch)

        # Save locally as JSON (one file per dataset per batch)
        output_file = output_dir / f"bronze_{dataset_key}_{client.batch_id[:8]}.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump({
                "metadata": client.get_metadata_envelope(),
                "record_count": len(all_records),
                "records": all_records,
            }, f, ensure_ascii=False, default=str)

        results[dataset_key] = len(all_records)
        console.print(f"  [green]Saved {len(all_records):,} records to {output_file}[/green]")

    return results


if __name__ == "__main__":
    # Quick test: fetch first page of claims
    print("Testing FEMA API connection...")
    client = FemaAPIClient("claims")
    count = 0
    for batch in client.stream_batches():
        count += len(batch)
        print(f"  Fetched {count:,} records...")
        if count >= 1000:
            break
    print(f"Test successful: {count} records retrieved")
    print(f"Metadata envelope: {client.get_metadata_envelope()}")
