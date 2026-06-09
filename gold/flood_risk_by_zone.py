"""
=============================================================================
GOLD LAYER — Flood Risk Stratification by Zone
=============================================================================

Risk stratification analysis: claims frequency, average severity, and
loss patterns by flood zone designation.

Answers: "What is the risk profile across different flood zones? How do
coastal zones (VE) compare to inland zones (AE/A)?"

Execution:
  python -m gold.flood_risk_by_zone
=============================================================================
"""

import json
from pathlib import Path
from typing import Dict, Any
from datetime import datetime, timezone
from collections import defaultdict

from rich.console import Console
from rich.table import Table

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import config
from config.code_mappings import FLOOD_ZONE_MAPPING

console = Console()


def compute(silver_dir: str, gold_dir: str) -> Dict[str, Any]:
    """
    Compute flood risk stratification from Silver claims data.

    Groups by flood zone and year, computing frequency, severity, and
    total claims paid.
    """
    silver_path = Path(silver_dir)
    claims_file = silver_path / "silver_claims.json"

    records = []
    if claims_file.exists():
        with open(claims_file) as f:
            data = json.load(f)
            records = data.get("valid_records", data.get("records", []))

    if not records:
        records = _get_sample_data()

    # Aggregate by (flood_zone, year, state)
    risk: Dict[tuple, Dict] = defaultdict(lambda: {
        "claim_count": 0, "total_paid": 0.0, "total_building_paid": 0.0,
        "total_contents_paid": 0.0, "policies": set(),
    })

    for r in records:
        zone = r.get("ratedFloodZone", r.get("floodZone", "UNK"))
        state = r.get("state", "UNK")
        date_str = r.get("dateOfLoss", "")
        year = date_str[:4] if date_str and len(date_str) >= 4 else "UNK"

        key = (zone, year, state)
        building_paid = float(r.get("amountPaidOnBuildingClaim", 0) or 0)
        contents_paid = float(r.get("amountPaidOnContentsClaim", 0) or 0)
        icc_paid = float(r.get("amountPaidOnIncreasedCostOfComplianceClaim", 0) or 0)

        risk[key]["claim_count"] += 1
        risk[key]["total_paid"] += building_paid + contents_paid + icc_paid
        risk[key]["total_building_paid"] += building_paid
        risk[key]["total_contents_paid"] += contents_paid

        pn = r.get("policyNumber")
        if pn:
            risk[key]["policies"].add(pn)

    # Build results with risk ranking
    results = []
    for (zone, year, state), v in sorted(risk.items()):
        avg_severity = round(v["total_paid"] / v["claim_count"], 2) \
                       if v["claim_count"] > 0 else 0

        zone_info = FLOOD_ZONE_MAPPING.get(zone, {})
        zone_label = zone_info.get("label", zone) if isinstance(zone_info, dict) else zone
        risk_level = zone_info.get("risk_level", "Unknown") if isinstance(zone_info, dict) else "Unknown"
        annual_chance = zone_info.get("annual_flood_chance", "Unknown") if isinstance(zone_info, dict) else "Unknown"

        results.append({
            "flood_zone": zone,
            "flood_zone_label": zone_label,
            "risk_level": risk_level,
            "annual_flood_chance": annual_chance,
            "year": year,
            "state": state,
            "claim_count": v["claim_count"],
            "total_paid": round(v["total_paid"], 2),
            "total_building_paid": round(v["total_building_paid"], 2),
            "total_contents_paid": round(v["total_contents_paid"], 2),
            "avg_severity": avg_severity,
            "policies_involved": len(v["policies"]),
            "claims_per_policy": round(v["claim_count"] / max(len(v["policies"]), 1), 3),
        })

    results.sort(key=lambda x: x["avg_severity"], reverse=True)

    # Save
    output_dir = Path(gold_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "gold_flood_risk_by_zone.json"

    with open(output_path, "w") as f:
        json.dump({
            "dataset": "gold_flood_risk_by_zone",
            "dcat_title": "Flood Risk Stratification by Zone",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "records": results,
        }, f, indent=2, default=str)

    return {
        "records": len(results),
        "zones": len(set(r["flood_zone"] for r in results)),
        "output": str(output_path),
    }


def _get_sample_data():
    return [
        {"state": "FL", "ratedFloodZone": "VE", "dateOfLoss": "2024-09-15",
         "policyNumber": "P001", "amountPaidOnBuildingClaim": 45000,
         "amountPaidOnContentsClaim": 12000,
         "amountPaidOnIncreasedCostOfComplianceClaim": 0},
        {"state": "FL", "ratedFloodZone": "AE", "dateOfLoss": "2024-08-20",
         "policyNumber": "P002", "amountPaidOnBuildingClaim": 65000,
         "amountPaidOnContentsClaim": 22000,
         "amountPaidOnIncreasedCostOfComplianceClaim": 5000},
        {"state": "LA", "ratedFloodZone": "VE", "dateOfLoss": "2024-07-10",
         "policyNumber": "P003", "amountPaidOnBuildingClaim": 120000,
         "amountPaidOnContentsClaim": 35000,
         "amountPaidOnIncreasedCostOfComplianceClaim": 15000},
        {"state": "TX", "ratedFloodZone": "X", "dateOfLoss": "2024-05-01",
         "policyNumber": "P004", "amountPaidOnBuildingClaim": 28000,
         "amountPaidOnContentsClaim": 8000,
         "amountPaidOnIncreasedCostOfComplianceClaim": 0},
        {"state": "NJ", "ratedFloodZone": "VE", "dateOfLoss": "2024-03-12",
         "policyNumber": "P005", "amountPaidOnBuildingClaim": 210000,
         "amountPaidOnContentsClaim": 48000,
         "amountPaidOnIncreasedCostOfComplianceClaim": 20000},
        {"state": "FL", "ratedFloodZone": "AH", "dateOfLoss": "2024-06-22",
         "policyNumber": "P006", "amountPaidOnBuildingClaim": 38000,
         "amountPaidOnContentsClaim": 10000,
         "amountPaidOnIncreasedCostOfComplianceClaim": 0},
    ]


def main():
    console.print("\n[bold cyan]GOLD LAYER — Flood Risk Stratification by Zone[/bold cyan]")
    console.print("=" * 60)

    result = compute(str(config.SILVER_DIR), str(config.GOLD_DIR))

    output_path = Path(result["output"])
    if output_path.exists():
        with open(output_path) as f:
            saved = json.load(f)

        table = Table(title="Flood Risk by Zone")
        table.add_column("Zone")
        table.add_column("Risk Level")
        table.add_column("Year")
        table.add_column("Claims", justify="right")
        table.add_column("Total Paid", justify="right")
        table.add_column("Avg Severity", justify="right")
        table.add_column("Claims/Policy", justify="right")

        for r in saved["records"]:
            risk_color = {"High": "red", "Moderate": "yellow",
                        "Low": "green", "Unknown": "dim"}.get(
                r["risk_level"], "white")

            table.add_row(
                f"{r['flood_zone']} ({r['flood_zone_label'][:25]})",
                f"[{risk_color}]{r['risk_level']}[/{risk_color}]",
                str(r["year"]),
                str(r["claim_count"]),
                f"${r['total_paid']:,.0f}",
                f"${r['avg_severity']:,.0f}",
                f"{r['claims_per_policy']:.3f}",
            )

        console.print(table)

    console.print(f"\n[bold green][OK] Flood Risk: {result['records']} segments, "
                  f"{result['zones']} unique zones[/bold green]")


if __name__ == "__main__":
    main()
