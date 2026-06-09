"""
=============================================================================
GOLD LAYER — Claims Summary Aggregation
=============================================================================

Pre-aggregated claims data with dimensions for time, geography, flood zone,
and occupancy type. Answers: "What are my claims trends over time?"

KPI: Claims count, total paid, average severity by multiple dimensions.

DCAT: This Gold table is cataloged as a dcat:Dataset in the Semantic Layer.

Execution:
  python -m gold.claim_summary
=============================================================================
"""

import json
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime, timezone
from collections import defaultdict

from rich.console import Console
from rich.table import Table

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import config

console = Console()


@dataclass
class ClaimSummaryRecord:
    """A single pre-aggregated claim summary row."""
    state: str
    rated_flood_zone: str
    year: int
    month: Optional[int]
    occupancy_type: Optional[int]
    claim_count: int
    total_building_paid: float
    total_contents_paid: float
    total_icc_paid: float
    avg_severity: float
    policies_involved: int


def compute(silver_dir: str, gold_dir: str) -> Dict[str, Any]:
    """
    Compute claims summary aggregations from Silver claims data.

    Args:
        silver_dir: Path to Silver layer output directory
        gold_dir: Path to Gold layer output directory

    Returns:
        Dict with records_processed, aggregations count, and output path
    """
    silver_path = Path(silver_dir) / "silver_claims.json"

    if not silver_path.exists():
        console.print(f"  [yellow][WARN] No Silver claims data at {silver_path}[/yellow]")
        return {"records": 0, "aggregations": 0, "error": "No Silver data found"}

    with open(silver_path) as f:
        data = json.load(f)

    records = data.get("valid_records", data.get("records", []))
    if not records:
        return {"records": 0, "aggregations": 0, "error": "Empty dataset"}

    # Aggregate claims by (state, flood_zone, year, month, occupancy)
    from collections import defaultdict
    agg: Dict[tuple, Dict] = defaultdict(lambda: {
        "claim_count": 0, "total_building": 0.0, "total_contents": 0.0,
        "total_icc": 0.0, "policies": set()
    })

    for r in records:
        state = r.get("state", "UNK")
        zone = r.get("ratedFloodZone", "UNK")
        date_str = r.get("dateOfLoss", "")
        year = int(date_str[:4]) if date_str and len(date_str) >= 4 else 0
        occ = r.get("occupancyType")
        policy = r.get("policyNumber", "")

        key = (state, zone, year, None, occ)
        agg[key]["claim_count"] += 1
        agg[key]["total_building"] += float(r.get("amountPaidOnBuildingClaim") or 0)
        agg[key]["total_contents"] += float(r.get("amountPaidOnContentsClaim") or 0)
        agg[key]["total_icc"] += float(r.get("amountPaidOnIncreasedCostOfComplianceClaim") or 0)
        if policy:
            agg[key]["policies"].add(policy)

    # Build summary records
    summary_records = []
    for (state, zone, year, month, occ), v in sorted(agg.items()):
        total = v["total_building"] + v["total_contents"] + v["total_icc"]
        avg = total / v["claim_count"] if v["claim_count"] > 0 else 0
        summary_records.append({
            "state": state, "rated_flood_zone": zone,
            "year": year, "occupancy_type": occ,
            "claim_count": v["claim_count"],
            "total_building_paid": round(v["total_building"], 2),
            "total_contents_paid": round(v["total_contents"], 2),
            "total_icc_paid": round(v["total_icc"], 2),
            "avg_severity": round(avg, 2),
            "policies_involved": len(v["policies"]),
        })

    # Save
    output_dir = Path(gold_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "gold_claim_summary.json"

    with open(output_path, "w") as f:
        json.dump({
            "dataset": "gold_claim_summary",
            "dcat_title": "Claims Summary Aggregation",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_aggregations": len(summary_records),
            "records": summary_records,
        }, f, indent=2, default=str)

    return {
        "records": len(summary_records),
        "aggregations": len(summary_records),
        "output": str(output_path),
    }


def main():
    """Demo: Claims summary aggregation with sample data."""
    console.print("\n[bold cyan]GOLD LAYER — Claims Summary Aggregation[/bold cyan]")
    console.print("=" * 60)

    # Sample data for demo
    sample = [
        {"state": "FL", "ratedFloodZone": "VE", "dateOfLoss": "2024-09-15",
         "occupancyType": 1, "policyNumber": "P001",
         "amountPaidOnBuildingClaim": 45000, "amountPaidOnContentsClaim": 12000,
         "amountPaidOnIncreasedCostOfComplianceClaim": 0},
        {"state": "FL", "ratedFloodZone": "AE", "dateOfLoss": "2024-08-20",
         "occupancyType": 1, "policyNumber": "P002",
         "amountPaidOnBuildingClaim": 65000, "amountPaidOnContentsClaim": 22000,
         "amountPaidOnIncreasedCostOfComplianceClaim": 5000},
        {"state": "LA", "ratedFloodZone": "VE", "dateOfLoss": "2024-07-10",
         "occupancyType": 1, "policyNumber": "P003",
         "amountPaidOnBuildingClaim": 120000, "amountPaidOnContentsClaim": 35000,
         "amountPaidOnIncreasedCostOfComplianceClaim": 15000},
        {"state": "TX", "ratedFloodZone": "X", "dateOfLoss": "2024-05-01",
         "occupancyType": 2, "policyNumber": "P004",
         "amountPaidOnBuildingClaim": 28000, "amountPaidOnContentsClaim": 8000,
         "amountPaidOnIncreasedCostOfComplianceClaim": 0},
    ]

    # Save temp Silver file for compute()
    tmp_silver = Path(config.SILVER_DIR)
    tmp_silver.mkdir(parents=True, exist_ok=True)
    with open(tmp_silver / "silver_claims.json", "w") as f:
        json.dump({"valid_records": sample}, f)

    result = compute(str(config.SILVER_DIR), str(config.GOLD_DIR))
    console.print(f"  Aggregations created: {result['records']}")
    console.print(f"  Output: {result.get('output', 'N/A')}")

    # Display summary
    table = Table(title="Claims Summary Sample")
    table.add_column("State")
    table.add_column("Zone")
    table.add_column("Claims")
    table.add_column("Total Paid", justify="right")
    table.add_column("Avg Severity", justify="right")

    for r in result.get("records", []) if isinstance(result.get("records"), list) else []:
        # Load from output
        pass

    if result["records"] > 0:
        output_path = Path(result["output"])
        if output_path.exists():
            with open(output_path) as f:
                saved = json.load(f)
            for r in saved["records"][:10]:
                table.add_row(
                    r["state"], r["rated_flood_zone"],
                    str(r["claim_count"]),
                    f"${r['total_building_paid'] + r['total_contents_paid'] + r['total_icc_paid']:,.0f}",
                    f"${r['avg_severity']:,.0f}",
                )
            console.print(table)

    console.print(f"\n[green][OK] Claim Summary: {result['records']} aggregations[/green]")


if __name__ == "__main__":
    main()
