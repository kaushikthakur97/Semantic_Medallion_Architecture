"""
=============================================================================
GOLD LAYER — Repetitive Loss Hotspot Detection
=============================================================================

Geographic clustering of repetitive and severe repetitive loss properties.

Answers: "Where are repeat claims clustering? Which counties have the
highest concentration of repetitive loss properties?"

KPI: Repetitive Loss Ratio = RL properties / Total claimed properties.

Execution:
  python -m gold.repetitive_loss_hotspots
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

console = Console()


def compute(silver_dir: str, gold_dir: str) -> Dict[str, Any]:
    """
    Detect repetitive loss hotspots from Silver multi-loss properties data.

    Groups properties by state/county/flood_zone and identifies clusters
    of repetitive loss (RL) and severe repetitive loss (SRL).
    """
    silver_path = Path(silver_dir)
    props_file = silver_path / "silver_properties.json"

    records: List[Dict] = []
    if props_file.exists():
        with open(props_file) as f:
            data = json.load(f)
            records = data.get("valid_records", data.get("records", []))

    if not records:
        # Use sample data for demo
        records = _get_sample_data()

    # Aggregate by geography
    hotspots: Dict[tuple, Dict] = defaultdict(lambda: {
        "rl_count": 0, "srl_count": 0, "total_losses": 0,
        "total_properties": 0, "avg_severity": 0.0, "severities": [],
    })

    for r in records:
        state = r.get("state", "UNK")
        county = r.get("county", r.get("countyCode", "UNK"))
        zone = r.get("floodZone", r.get("ratedFloodZone", "UNK"))
        total_losses = int(r.get("totalLosses", r.get("numberOfLosses", 0)) or 0)
        is_rl = total_losses >= 2
        is_srl = total_losses >= 4

        key = (state, str(county), zone)
        hotspots[key]["total_properties"] += 1
        hotspots[key]["total_losses"] += total_losses
        if is_rl:
            hotspots[key]["rl_count"] += 1
        if is_srl:
            hotspots[key]["srl_count"] += 1

        severity = float(r.get("buildingDamageAmount", 0) or 0) + \
                   float(r.get("contentsDamageAmount", 0) or 0)
        hotspots[key]["severities"].append(severity)

    # Compute averages and build results
    results = []
    for (state, county, zone), v in sorted(hotspots.items()):
        v["avg_severity"] = round(
            sum(v["severities"]) / len(v["severities"]), 2
        ) if v["severities"] else 0.0
        del v["severities"]

        rl_concentration = (v["rl_count"] / v["total_properties"] * 100) \
                          if v["total_properties"] > 0 else 0

        results.append({
            "state": state, "county": county, "flood_zone": zone,
            "total_properties": v["total_properties"],
            "rl_property_count": v["rl_count"],
            "srl_property_count": v["srl_count"],
            "cumulative_losses": v["total_losses"],
            "avg_claim_severity": v["avg_severity"],
            "rl_concentration_pct": round(rl_concentration, 1),
            "hotspot_severity": "Critical" if rl_concentration > 50
                               else "High" if rl_concentration > 30
                               else "Moderate" if rl_concentration > 15
                               else "Low",
        })

    # Sort by RL concentration descending
    results.sort(key=lambda x: x["rl_concentration_pct"], reverse=True)

    # Save
    output_dir = Path(gold_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "gold_repetitive_loss_hotspots.json"

    with open(output_path, "w") as f:
        json.dump({
            "dataset": "gold_repetitive_loss_hotspots",
            "dcat_title": "Repetitive Loss Hotspot Detection",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "records": results,
        }, f, indent=2, default=str)

    return {
        "records": len(results),
        "hotspots": sum(1 for r in results if r["rl_concentration_pct"] > 30),
        "output": str(output_path),
    }


def _get_sample_data() -> List[Dict]:
    """Sample NFIP multiple loss property data for demo."""
    return [
        {"state": "FL", "county": "Miami-Dade", "floodZone": "VE",
         "totalLosses": 5, "buildingDamageAmount": 250000, "contentsDamageAmount": 50000},
        {"state": "FL", "county": "Miami-Dade", "floodZone": "AE",
         "totalLosses": 3, "buildingDamageAmount": 180000, "contentsDamageAmount": 35000},
        {"state": "FL", "county": "Broward", "floodZone": "AE",
         "totalLosses": 2, "buildingDamageAmount": 90000, "contentsDamageAmount": 20000},
        {"state": "LA", "county": "Orleans", "floodZone": "VE",
         "totalLosses": 6, "buildingDamageAmount": 320000, "contentsDamageAmount": 80000},
        {"state": "LA", "county": "Jefferson", "floodZone": "AE",
         "totalLosses": 4, "buildingDamageAmount": 200000, "contentsDamageAmount": 40000},
        {"state": "NJ", "county": "Ocean", "floodZone": "VE",
         "totalLosses": 4, "buildingDamageAmount": 280000, "contentsDamageAmount": 65000},
        {"state": "TX", "county": "Harris", "floodZone": "X",
         "totalLosses": 1, "buildingDamageAmount": 30000, "contentsDamageAmount": 5000},
        {"state": "FL", "county": "Monroe", "floodZone": "VE",
         "totalLosses": 2, "buildingDamageAmount": 150000, "contentsDamageAmount": 30000},
    ]


def main():
    """Demo: Repetitive loss hotspot detection."""
    console.print("\n[bold cyan]GOLD LAYER — Repetitive Loss Hotspot Detection[/bold cyan]")
    console.print("=" * 60)

    result = compute(str(config.SILVER_DIR), str(config.GOLD_DIR))

    output_path = Path(result["output"])
    if output_path.exists():
        with open(output_path) as f:
            saved = json.load(f)

        table = Table(title="Repetitive Loss Hotspots")
        table.add_column("State")
        table.add_column("County")
        table.add_column("Zone")
        table.add_column("Properties", justify="right")
        table.add_column("RL Count", justify="right")
        table.add_column("RL %", justify="right")
        table.add_column("Severity")

        for r in saved["records"]:
            color = {"Critical": "red", "High": "yellow",
                    "Moderate": "cyan", "Low": "green"}.get(r["hotspot_severity"], "white")

            table.add_row(
                r["state"], r["county"], r["flood_zone"],
                str(r["total_properties"]),
                str(r["rl_property_count"]),
                f"{r['rl_concentration_pct']}%",
                f"[{color}]{r['hotspot_severity']}[/{color}]",
            )

        console.print(table)

    console.print(f"\n[bold green][OK] Repetitive Loss: {result['records']} locations, "
                  f"{result['hotspots']} high-concentration hotspots[/bold green]")


if __name__ == "__main__":
    main()
