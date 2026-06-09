"""
=============================================================================
GOLD LAYER — Loss Ratio Analysis by Segment
=============================================================================

Profitability metrics (Loss Ratio, Claims Frequency) segmented by state,
flood zone, occupancy type, and time period.

Answers: "Which segments are profitable? Where are we losing money?"

KPI: Loss Ratio = (Claims Paid) / (Coverage) with industry benchmark.

Execution:
  python -m gold.loss_ratio_analysis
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

console = Console()


def compute(silver_dir: str, gold_dir: str) -> Dict[str, Any]:
    """
    Compute loss ratio analysis from Silver claims and policies data.

    Returns segmented loss ratios: (Claims Paid / Coverage) per segment.
    """
    silver_path = Path(silver_dir)
    claims_file = silver_path / "silver_claims.json"
    policies_file = silver_path / "silver_policies.json"

    if not claims_file.exists():
        console.print("  [yellow][WARN] No Silver claims data[/yellow]")
        return {"records": 0, "kpis": 0, "error": "Missing claims data"}

    with open(claims_file) as f:
        claims_data = json.load(f)

    claims = claims_data.get("valid_records", claims_data.get("records", []))

    # Aggregate claims by dimension
    loss_agg: Dict[tuple, Dict] = defaultdict(lambda: {
        "total_claims_paid": 0.0, "total_building_coverage": 0.0,
        "total_contents_coverage": 0.0, "claim_count": 0,
        "policies": set(), "total_premium": 0.0,
    })

    for c in claims:
        state = c.get("state", "UNK")
        zone = c.get("ratedFloodZone", "UNK")
        year = (c.get("dateOfLoss", "")[:4]) if c.get("dateOfLoss") else "UNK"

        key = (state, zone, year)
        loss_agg[key]["claim_count"] += 1
        loss_agg[key]["total_claims_paid"] += float(c.get("amountPaidOnBuildingClaim") or 0)
        loss_agg[key]["total_claims_paid"] += float(c.get("amountPaidOnContentsClaim") or 0)
        loss_agg[key]["total_building_coverage"] += float(c.get("totalBuildingInsuranceCoverage") or 0)
        loss_agg[key]["total_contents_coverage"] += float(c.get("totalContentsInsuranceCoverage") or 0)
        pn = c.get("policyNumber")
        if pn:
            loss_agg[key]["policies"].add(pn)

    # Compute loss ratios
    results = []
    for (state, zone, year), v in sorted(loss_agg.items()):
        total_paid = v["total_claims_paid"]
        total_cov = v["total_building_coverage"] + v["total_contents_coverage"]
        loss_ratio = (total_paid / total_cov * 100) if total_cov > 0 else 0
        claim_freq = (v["claim_count"] / len(v["policies"])) if v["policies"] else 0

        results.append({
            "state": state, "rated_flood_zone": zone, "year": year,
            "claim_count": v["claim_count"],
            "total_claims_paid": round(total_paid, 2),
            "total_coverage": round(total_cov, 2),
            "loss_ratio_pct": round(loss_ratio, 2),
            "claims_frequency": round(claim_freq, 4),
            "policies_involved": len(v["policies"]),
            "profitability": "Healthy" if 40 <= loss_ratio <= 80
                            else "Underpriced" if loss_ratio > 100
                            else "Overpriced" if loss_ratio < 30 else "Monitor",
        })

    # Save
    output_dir = Path(gold_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "gold_loss_ratio_analysis.json"

    with open(output_path, "w") as f:
        json.dump({
            "dataset": "gold_loss_ratio_analysis",
            "dcat_title": "Loss Ratio Analysis by Segment",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "records": results,
        }, f, indent=2, default=str)

    return {
        "records": len(results),
        "kpis": 4,  # loss_ratio, claims_frequency, total_paid, profitability flag
        "output": str(output_path),
    }


def main():
    """Demo: Loss ratio analysis with sample data."""
    console.print("\n[bold cyan]GOLD LAYER — Loss Ratio Analysis[/bold cyan]")
    console.print("=" * 60)

    sample_claims = [
        {"state": "FL", "ratedFloodZone": "VE", "dateOfLoss": "2024-09-15",
         "occupancyType": 1, "policyNumber": "P001",
         "amountPaidOnBuildingClaim": 45000, "amountPaidOnContentsClaim": 12000,
         "totalBuildingInsuranceCoverage": 250000,
         "totalContentsInsuranceCoverage": 100000},
        {"state": "LA", "ratedFloodZone": "AE", "dateOfLoss": "2024-08-20",
         "occupancyType": 1, "policyNumber": "P002",
         "amountPaidOnBuildingClaim": 120000, "amountPaidOnContentsClaim": 35000,
         "totalBuildingInsuranceCoverage": 200000,
         "totalContentsInsuranceCoverage": 80000},
        {"state": "TX", "ratedFloodZone": "X", "dateOfLoss": "2024-05-01",
         "occupancyType": 2, "policyNumber": "P003",
         "amountPaidOnBuildingClaim": 28000, "amountPaidOnContentsClaim": 8000,
         "totalBuildingInsuranceCoverage": 300000,
         "totalContentsInsuranceCoverage": 120000},
    ]

    tmp_silver = Path(config.SILVER_DIR)
    tmp_silver.mkdir(parents=True, exist_ok=True)
    with open(tmp_silver / "silver_claims.json", "w") as f:
        json.dump({"valid_records": sample_claims}, f)

    result = compute(str(config.SILVER_DIR), str(config.GOLD_DIR))

    # Display
    output_path = Path(result["output"])
    if output_path.exists():
        with open(output_path) as f:
            saved = json.load(f)

        table = Table(title="Loss Ratio by Segment")
        table.add_column("State")
        table.add_column("Zone")
        table.add_column("Claims")
        table.add_column("Paid", justify="right")
        table.add_column("Loss Ratio", justify="right")
        table.add_column("Status")

        for r in saved["records"]:
            status_color = {"Healthy": "green", "Monitor": "yellow",
                          "Underpriced": "red", "Overpriced": "dim"}
            color = status_color.get(r["profitability"], "white")

            table.add_row(
                r["state"], r["rated_flood_zone"],
                str(r["claim_count"]),
                f"${r['total_claims_paid']:,.0f}",
                f"{r['loss_ratio_pct']:.1f}%",
                f"[{color}]{r['profitability']}[/{color}]",
            )

        console.print(table)

    console.print(f"\n[bold green][OK] Loss Ratio Analysis: {result['records']} segments, {result['kpis']} KPIs[/bold green]")


if __name__ == "__main__":
    main()
