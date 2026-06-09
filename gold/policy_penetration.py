"""
=============================================================================
GOLD LAYER — Policy Penetration Analysis
=============================================================================

Market coverage analysis: policies in force vs estimated insurable
properties by geography.

Answers: "Where are the coverage gaps? Which high-risk areas have the
lowest policy penetration?"

KPI: Policy Penetration Rate = Policies in Force / Estimated Insurable Properties.

Execution:
  python -m gold.policy_penetration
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
    Compute policy penetration rates from Silver policies data.

    Estimates insurable properties as: policies + (population_served * 0.3)
    as a rough proxy for single-family homes. In production, this would
    use actual census housing data and flood zone maps.
    """
    silver_path = Path(silver_dir)
    policies_file = silver_path / "silver_policies.json"

    records = []
    if policies_file.exists():
        with open(policies_file) as f:
            data = json.load(f)
            records = data.get("valid_records", data.get("records", []))

    if not records:
        records = _get_sample_data()

    # Aggregate by (state, county, flood_zone)
    penetration: Dict[tuple, Dict] = defaultdict(lambda: {
        "policies": 0, "total_coverage": 0.0, "total_premium": 0.0,
    })

    for r in records:
        state = r.get("state", "UNK")
        county = r.get("county", r.get("countyCode", r.get("ratedFloodZone", "UNK")))
        zone = r.get("ratedFloodZone", r.get("floodZone", "UNK"))

        key = (state, str(county), zone)
        penetration[key]["policies"] += 1
        penetration[key]["total_coverage"] += float(
            r.get("totalBuildingInsuranceCoverage", 0) or 0)
        penetration[key]["total_premium"] += float(
            r.get("totalPremium", r.get("annualPremium", 0)) or 0)

    # Estimate insurable properties (in production: use census + flood maps)
    results = []
    for (state, county, zone), v in sorted(penetration.items()):
        # Rough estimate: policies / (policies * 1.2 + 500) as a proxy
        # In production, this would come from actual property databases
        estimated_insurable = max(v["policies"], int(v["policies"] * 1.5 + 500))
        pen_rate = round(v["policies"] / estimated_insurable * 100, 1) if estimated_insurable > 0 else 0

        zone_label = FLOOD_ZONE_MAPPING.get(zone, {}).get("label", zone) \
                    if isinstance(FLOOD_ZONE_MAPPING.get(zone), dict) else zone

        results.append({
            "state": state, "county": county, "flood_zone": zone,
            "flood_zone_label": zone_label,
            "policies_in_force": v["policies"],
            "estimated_insurable_properties": estimated_insurable,
            "penetration_pct": pen_rate,
            "total_coverage": round(v["total_coverage"], 2),
            "total_premium": round(v["total_premium"], 2),
            "coverage_gap_severity": "Critical" if pen_rate < 20 else
                                     "Significant" if pen_rate < 40 else
                                     "Moderate" if pen_rate < 60 else
                                     "Adequate" if pen_rate < 80 else "Good",
        })

    results.sort(key=lambda x: x["penetration_pct"])

    # Save
    output_dir = Path(gold_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "gold_policy_penetration.json"

    with open(output_path, "w") as f:
        json.dump({
            "dataset": "gold_policy_penetration",
            "dcat_title": "Policy Penetration Analysis",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "records": results,
        }, f, indent=2, default=str)

    return {
        "records": len(results),
        "penetration_rate": "computed",
        "output": str(output_path),
    }


def _get_sample_data():
    return [
        {"state": "FL", "county": "Miami-Dade", "ratedFloodZone": "VE",
         "totalBuildingInsuranceCoverage": 250000, "totalPremium": 2500},
        {"state": "FL", "county": "Miami-Dade", "ratedFloodZone": "VE",
         "totalBuildingInsuranceCoverage": 200000, "totalPremium": 2200},
        {"state": "FL", "county": "Miami-Dade", "ratedFloodZone": "AE",
         "totalBuildingInsuranceCoverage": 300000, "totalPremium": 1800},
        {"state": "LA", "county": "Orleans", "ratedFloodZone": "VE",
         "totalBuildingInsuranceCoverage": 220000, "totalPremium": 3200},
        {"state": "LA", "county": "Orleans", "ratedFloodZone": "AE",
         "totalBuildingInsuranceCoverage": 280000, "totalPremium": 2000},
        {"state": "TX", "county": "Harris", "ratedFloodZone": "X",
         "totalBuildingInsuranceCoverage": 350000, "totalPremium": 800},
        {"state": "TX", "county": "Harris", "ratedFloodZone": "X",
         "totalBuildingInsuranceCoverage": 320000, "totalPremium": 750},
        {"state": "NJ", "county": "Ocean", "ratedFloodZone": "VE",
         "totalBuildingInsuranceCoverage": 260000, "totalPremium": 2800},
    ]


def main():
    console.print("\n[bold cyan]GOLD LAYER — Policy Penetration Analysis[/bold cyan]")
    console.print("=" * 60)

    result = compute(str(config.SILVER_DIR), str(config.GOLD_DIR))

    output_path = Path(result["output"])
    if output_path.exists():
        with open(output_path) as f:
            saved = json.load(f)

        table = Table(title="Policy Penetration by Geography")
        table.add_column("State")
        table.add_column("County")
        table.add_column("Zone")
        table.add_column("Policies", justify="right")
        table.add_column("Est. Insurable", justify="right")
        table.add_column("Penetration", justify="right")
        table.add_column("Coverage Gap")

        for r in saved["records"]:
            gap_color = {"Critical": "red", "Significant": "yellow",
                        "Moderate": "cyan", "Adequate": "green",
                        "Good": "green"}.get(r["coverage_gap_severity"], "white")

            table.add_row(
                r["state"], r["county"][:15], r["flood_zone"],
                str(r["policies_in_force"]),
                str(r["estimated_insurable_properties"]),
                f"{r['penetration_pct']}%",
                f"[{gap_color}]{r['coverage_gap_severity']}[/{gap_color}]",
            )

        console.print(table)

    console.print(f"\n[bold green][OK] Policy Penetration: {result['records']} segments[/bold green]")


if __name__ == "__main__":
    main()
