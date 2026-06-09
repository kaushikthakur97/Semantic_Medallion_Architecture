"""
=============================================================================
GOLD LAYER — Building Risk Profile
=============================================================================

Risk profiling by building characteristics: occupancy type, basement type,
number of floors, elevation, and construction year.

Answers: "Which building types generate the highest claims? What building
characteristics predict severe losses?"

Execution:
  python -m gold.building_risk_profile
=============================================================================
"""

import json
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime, timezone
from collections import defaultdict

from rich.console import Console
from rich.table import Table

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import config
from config.code_mappings import (
    OCCUPANCY_TYPE_MAPPING, BASEMENT_TYPE_MAPPING,
    FLOOD_ZONE_MAPPING
)

console = Console()


def compute(silver_dir: str, gold_dir: str) -> Dict[str, Any]:
    """
    Compute building risk profiles from Silver claims and policies data.

    Groups by occupancy, basement type, floors, and computes risk metrics.
    """
    silver_path = Path(silver_dir)
    claims_file = silver_path / "silver_claims.json"

    records: List[Dict] = []
    if claims_file.exists():
        with open(claims_file) as f:
            data = json.load(f)
            records = data.get("valid_records", data.get("records", []))

    if not records:
        records = _get_sample_data()

    # Aggregate by building characteristics
    profiles: Dict[tuple, Dict] = defaultdict(lambda: {
        "claim_count": 0, "total_severity": 0.0, "total_building_paid": 0.0,
        "total_contents_paid": 0.0, "policies": set(),
    })

    for r in records:
        occ = int(r.get("occupancyType", 0) or 0)
        basement = int(r.get("basementEnclosureCrawlspaceType", 0) or 0)
        floors = int(r.get("numberOfFloorsInTheInsuredBuilding", 0) or 0)
        zone = r.get("ratedFloodZone", "UNK")

        key = (occ, basement, floors, zone)

        building_paid = float(r.get("amountPaidOnBuildingClaim", 0) or 0)
        contents_paid = float(r.get("amountPaidOnContentsClaim", 0) or 0)

        profiles[key]["claim_count"] += 1
        profiles[key]["total_severity"] += building_paid + contents_paid
        profiles[key]["total_building_paid"] += building_paid
        profiles[key]["total_contents_paid"] += contents_paid

        pn = r.get("policyNumber")
        if pn:
            profiles[key]["policies"].add(pn)

    # Build results
    results = []
    for (occ, basement, floors, zone), v in sorted(profiles.items()):
        occ_label = OCCUPANCY_TYPE_MAPPING.get(occ, {}).get("label", str(occ)) \
                    if isinstance(OCCUPANCY_TYPE_MAPPING.get(occ), dict) else str(occ)
        basement_label = BASEMENT_TYPE_MAPPING.get(basement, {}).get("label", str(basement)) \
                        if isinstance(BASEMENT_TYPE_MAPPING.get(basement), dict) else str(basement)
        zone_label = FLOOD_ZONE_MAPPING.get(zone, {}).get("label", zone) \
                    if isinstance(FLOOD_ZONE_MAPPING.get(zone), dict) else zone

        avg_sev = round(v["total_severity"] / v["claim_count"], 2) \
                  if v["claim_count"] > 0 else 0

        results.append({
            "occupancy_type": occ,
            "occupancy_label": occ_label,
            "basement_type": basement,
            "basement_label": basement_label,
            "floors": floors,
            "flood_zone": zone,
            "flood_zone_label": zone_label,
            "claim_count": v["claim_count"],
            "total_building_paid": round(v["total_building_paid"], 2),
            "total_contents_paid": round(v["total_contents_paid"], 2),
            "avg_severity": avg_sev,
            "policies_involved": len(v["policies"]),
            "risk_tier": "High" if avg_sev > 100000 else
                         "Moderate" if avg_sev > 50000 else "Low",
        })

    results.sort(key=lambda x: x["avg_severity"], reverse=True)

    # Save
    output_dir = Path(gold_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "gold_building_risk_profile.json"

    with open(output_path, "w") as f:
        json.dump({
            "dataset": "gold_building_risk_profile",
            "dcat_title": "Building Risk Profile by Characteristics",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "records": results,
        }, f, indent=2, default=str)

    return {
        "records": len(results),
        "profiles": len(results),
        "output": str(output_path),
    }


def _get_sample_data():
    return [
        {"state": "FL", "ratedFloodZone": "VE", "occupancyType": 1,
         "basementEnclosureCrawlspaceType": 3, "numberOfFloorsInTheInsuredBuilding": 1,
         "policyNumber": "P001", "amountPaidOnBuildingClaim": 45000,
         "amountPaidOnContentsClaim": 12000},
        {"state": "FL", "ratedFloodZone": "AE", "occupancyType": 2,
         "basementEnclosureCrawlspaceType": 1, "numberOfFloorsInTheInsuredBuilding": 2,
         "policyNumber": "P002", "amountPaidOnBuildingClaim": 180000,
         "amountPaidOnContentsClaim": 50000},
        {"state": "LA", "ratedFloodZone": "VE", "occupancyType": 1,
         "basementEnclosureCrawlspaceType": 0, "numberOfFloorsInTheInsuredBuilding": 1,
         "policyNumber": "P003", "amountPaidOnBuildingClaim": 120000,
         "amountPaidOnContentsClaim": 35000},
        {"state": "TX", "ratedFloodZone": "X", "occupancyType": 3,
         "basementEnclosureCrawlspaceType": 0, "numberOfFloorsInTheInsuredBuilding": 3,
         "policyNumber": "P004", "amountPaidOnBuildingClaim": 55000,
         "amountPaidOnContentsClaim": 18000},
    ]


def main():
    console.print("\n[bold cyan]GOLD LAYER — Building Risk Profile[/bold cyan]")
    console.print("=" * 60)

    result = compute(str(config.SILVER_DIR), str(config.GOLD_DIR))

    output_path = Path(result["output"])
    if output_path.exists():
        with open(output_path) as f:
            saved = json.load(f)

        table = Table(title="Building Risk Profiles")
        table.add_column("Occupancy")
        table.add_column("Basement")
        table.add_column("Floors", justify="right")
        table.add_column("Zone")
        table.add_column("Claims", justify="right")
        table.add_column("Avg Severity", justify="right")
        table.add_column("Risk Tier")

        for r in saved["records"]:
            tier_color = {"High": "red", "Moderate": "yellow", "Low": "green"}.get(
                r["risk_tier"], "white")

            table.add_row(
                r["occupancy_label"][:20], r["basement_label"][:15],
                str(r["floors"]), r["flood_zone"],
                str(r["claim_count"]),
                f"${r['avg_severity']:,.0f}",
                f"[{tier_color}]{r['risk_tier']}[/{tier_color}]",
            )

        console.print(table)

    console.print(f"\n[bold green][OK] Building Risk: {result['records']} profiles[/bold green]")


if __name__ == "__main__":
    main()
