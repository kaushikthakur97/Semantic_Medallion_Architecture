"""
=============================================================================
GOLD LAYER — Claims Severity Trends (Time Series)
=============================================================================

Monthly claims severity trends segmented by state and flood zone.

Answers: "Are claim costs increasing over time? How have severities changed
year-over-year for different flood zones?"

KPI: Average severity, median severity, YoY change %.

Execution:
  python -m gold.severity_trends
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
    Compute claims severity trends from Silver claims data.

    Produces monthly severity per state/zone with year-over-year change.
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

    # Aggregate by (state, zone, year, month)
    trends: Dict[tuple, Dict] = defaultdict(lambda: {
        "claim_count": 0, "total_severity": 0.0, "severities": [],
    })

    for r in records:
        state = r.get("state", "UNK")
        zone = r.get("ratedFloodZone", "UNK")
        date_str = r.get("dateOfLoss", "")
        year = int(date_str[:4]) if date_str and len(date_str) >= 4 else 0
        month = int(date_str[5:7]) if date_str and len(date_str) >= 7 else 0

        severity = float(r.get("amountPaidOnBuildingClaim", 0) or 0) + \
                   float(r.get("amountPaidOnContentsClaim", 0) or 0)

        key = (state, zone, year, month)
        trends[key]["claim_count"] += 1
        trends[key]["total_severity"] += severity
        trends[key]["severities"].append(severity)

    # Build results with YoY change
    results = []
    prev_year_severity: Dict[tuple, float] = {}

    for (state, zone, year, month), v in sorted(trends.items()):
        avg_sev = round(v["total_severity"] / v["claim_count"], 2) if v["claim_count"] > 0 else 0
        sorted_sev = sorted(v["severities"])
        median_sev = round(sorted_sev[len(sorted_sev) // 2], 2) if sorted_sev else 0

        # YoY change — compare same (state, zone, month) from previous year
        prev_key = (state, zone, year - 1, month)
        prev_sev = prev_year_severity.get(prev_key)
        yoy_change = round(((avg_sev - prev_sev) / prev_sev * 100), 1) \
                     if prev_sev and prev_sev > 0 else None

        prev_year_severity[(state, zone, year, month)] = avg_sev

        results.append({
            "state": state, "rated_flood_zone": zone,
            "year": year, "month": month,
            "claim_count": v["claim_count"],
            "avg_severity": avg_sev,
            "median_severity": median_sev,
            "yoy_change_pct": yoy_change,
            "trend_direction": "Increasing" if yoy_change and yoy_change > 5 else
                              "Decreasing" if yoy_change and yoy_change < -5 else
                              "Stable" if yoy_change is not None else "Baseline",
        })

    # Save
    output_dir = Path(gold_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "gold_severity_trends.json"

    with open(output_path, "w") as f:
        json.dump({
            "dataset": "gold_severity_trends",
            "dcat_title": "Claims Severity Time Series",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "records": results,
        }, f, indent=2, default=str)

    return {
        "records": len(results),
        "yoy_computed": sum(1 for r in results if r["yoy_change_pct"] is not None) > 0,
        "output": str(output_path),
    }


def _get_sample_data():
    return [
        {"state": "FL", "ratedFloodZone": "VE", "dateOfLoss": "2023-09-15",
         "amountPaidOnBuildingClaim": 42000, "amountPaidOnContentsClaim": 11000},
        {"state": "FL", "ratedFloodZone": "VE", "dateOfLoss": "2024-09-20",
         "amountPaidOnBuildingClaim": 48000, "amountPaidOnContentsClaim": 13000},
        {"state": "FL", "ratedFloodZone": "AE", "dateOfLoss": "2023-08-10",
         "amountPaidOnBuildingClaim": 58000, "amountPaidOnContentsClaim": 20000},
        {"state": "FL", "ratedFloodZone": "AE", "dateOfLoss": "2024-08-15",
         "amountPaidOnBuildingClaim": 65000, "amountPaidOnContentsClaim": 24000},
        {"state": "LA", "ratedFloodZone": "VE", "dateOfLoss": "2023-07-01",
         "amountPaidOnBuildingClaim": 110000, "amountPaidOnContentsClaim": 32000},
        {"state": "LA", "ratedFloodZone": "VE", "dateOfLoss": "2024-07-05",
         "amountPaidOnBuildingClaim": 125000, "amountPaidOnContentsClaim": 38000},
    ]


def main():
    console.print("\n[bold cyan]GOLD LAYER — Claims Severity Trends[/bold cyan]")
    console.print("=" * 60)

    result = compute(str(config.SILVER_DIR), str(config.GOLD_DIR))

    output_path = Path(result["output"])
    if output_path.exists():
        with open(output_path) as f:
            saved = json.load(f)

        table = Table(title="Severity Trends (YoY Change)")
        table.add_column("State")
        table.add_column("Zone")
        table.add_column("Year-Month")
        table.add_column("Claims", justify="right")
        table.add_column("Avg Severity", justify="right")
        table.add_column("YoY Change", justify="right")
        table.add_column("Trend")

        for r in saved["records"]:
            yoy_str = f"{r['yoy_change_pct']:+.1f}%" if r["yoy_change_pct"] is not None else "N/A"
            trend_color = {"Increasing": "red", "Decreasing": "green",
                          "Stable": "cyan", "Baseline": "dim"
                          }.get(r["trend_direction"], "white")

            table.add_row(
                r["state"], r["rated_flood_zone"],
                f"{r['year']}-{r['month']:02d}",
                str(r["claim_count"]),
                f"${r['avg_severity']:,.0f}",
                yoy_str,
                f"[{trend_color}]{r['trend_direction']}[/{trend_color}]",
            )

        console.print(table)

    console.print(f"\n[bold green][OK] Severity Trends: {result['records']} time periods, "
                  f"YoY computed: {result['yoy_computed']}[/bold green]")


if __name__ == "__main__":
    main()
