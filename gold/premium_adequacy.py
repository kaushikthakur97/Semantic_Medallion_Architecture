"""
=============================================================================
GOLD LAYER — Premium Adequacy Analysis
=============================================================================

Pricing effectiveness analysis: Are premiums adequately covering claims?

Answers: "Is our flood book profitable at current premium levels? Which
segments are underpriced?"

KPI: Premium Adequacy Ratio = Premium Collected / Claims Paid.
     Ratio < 1.0 = underpriced (claims exceed premiums).

Execution:
  python -m gold.premium_adequacy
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
from config.code_mappings import FLOOD_ZONE_MAPPING

console = Console()


def compute(silver_dir: str, gold_dir: str) -> Dict[str, Any]:
    """
    Compute premium adequacy from Silver claims and policies data.

    Joins claims to policies (by policyNumber) to compute:
      Premium Adequacy = SUM(Premium) / NULLIF(SUM(Claims_Paid), 0)
    """
    silver_path = Path(silver_dir)
    claims_file = silver_path / "silver_claims.json"
    policies_file = silver_path / "silver_policies.json"

    claims: List[Dict] = []
    policies: List[Dict] = []

    if claims_file.exists():
        with open(claims_file) as f:
            data = json.load(f)
            claims = data.get("valid_records", data.get("records", []))

    if policies_file.exists():
        with open(policies_file) as f:
            data = json.load(f)
            policies = data.get("valid_records", data.get("records", []))

    if not claims and not policies:
        claims = _get_sample_claims()
        policies = _get_sample_policies()

    # Build policy lookup: policyNumber -> total_premium
    policy_premiums: Dict[str, float] = {}
    for p in policies:
        pn = p.get("policyNumber", "")
        premium = float(p.get("totalPremium", p.get("annualPremium", 0)) or 0)
        if pn:
            policy_premiums[pn] = policy_premiums.get(pn, 0) + premium

    # Aggregate by dimensions
    adequacy: Dict[tuple, Dict] = defaultdict(lambda: {
        "total_claims_paid": 0.0, "total_premium": 0.0, "claim_count": 0,
    })

    for c in claims:
        state = c.get("state", "UNK")
        zone = c.get("ratedFloodZone", "UNK")
        date_str = c.get("dateOfLoss", "")
        year = date_str[:4] if date_str and len(date_str) >= 4 else "UNK"

        pn = c.get("policyNumber", "")
        premium = policy_premiums.get(pn, 0)

        claims_paid = float(c.get("amountPaidOnBuildingClaim", 0) or 0) + \
                      float(c.get("amountPaidOnContentsClaim", 0) or 0)

        key = (state, zone, year)
        adequacy[key]["total_claims_paid"] += claims_paid
        adequacy[key]["total_premium"] += premium
        adequacy[key]["claim_count"] += 1

    # Compute ratios
    results = []
    for (state, zone, year), v in sorted(adequacy.items()):
        ratio = round(v["total_premium"] / v["total_claims_paid"], 2) \
                if v["total_claims_paid"] > 0 else float("inf")

        results.append({
            "state": state, "rated_flood_zone": zone, "year": year,
            "claim_count": v["claim_count"],
            "total_premium_collected": round(v["total_premium"], 2),
            "total_claims_paid": round(v["total_claims_paid"], 2),
            "adequacy_ratio": ratio,
            "pricing_status": "Adequate" if 1.0 <= ratio <= 3.0 else
                              "Underpriced" if ratio < 1.0 else
                              "Overpriced" if ratio > 5.0 else "Monitor",
            "profit_loss": round(v["total_premium"] - v["total_claims_paid"], 2),
        })

    results.sort(key=lambda x: x["adequacy_ratio"] if x["adequacy_ratio"] != float("inf") else 999)

    # Save
    output_dir = Path(gold_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "gold_premium_adequacy.json"

    with open(output_path, "w") as f:
        json.dump({
            "dataset": "gold_premium_adequacy",
            "dcat_title": "Premium Adequacy Analysis",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "records": results,
        }, f, indent=2, default=str)

    return {
        "records": len(results),
        "adequacy_ratio": "computed",
        "output": str(output_path),
    }


def _get_sample_claims():
    return [
        {"state": "FL", "ratedFloodZone": "VE", "dateOfLoss": "2024-09-15",
         "policyNumber": "P001", "amountPaidOnBuildingClaim": 45000,
         "amountPaidOnContentsClaim": 12000},
        {"state": "FL", "ratedFloodZone": "AE", "dateOfLoss": "2024-08-20",
         "policyNumber": "P002", "amountPaidOnBuildingClaim": 120000,
         "amountPaidOnContentsClaim": 35000},
        {"state": "LA", "ratedFloodZone": "VE", "dateOfLoss": "2024-07-10",
         "policyNumber": "P003", "amountPaidOnBuildingClaim": 95000,
         "amountPaidOnContentsClaim": 28000},
        {"state": "TX", "ratedFloodZone": "X", "dateOfLoss": "2024-05-01",
         "policyNumber": "P004", "amountPaidOnBuildingClaim": 28000,
         "amountPaidOnContentsClaim": 8000},
    ]


def _get_sample_policies():
    return [
        {"policyNumber": "P001", "state": "FL", "ratedFloodZone": "VE",
         "annualPremium": 3200, "totalPremium": 3200},
        {"policyNumber": "P002", "state": "FL", "ratedFloodZone": "AE",
         "annualPremium": 1800, "totalPremium": 1800},
        {"policyNumber": "P003", "state": "LA", "ratedFloodZone": "VE",
         "annualPremium": 2800, "totalPremium": 2800},
        {"policyNumber": "P004", "state": "TX", "ratedFloodZone": "X",
         "annualPremium": 750, "totalPremium": 750},
    ]


def main():
    console.print("\n[bold cyan]GOLD LAYER — Premium Adequacy Analysis[/bold cyan]")
    console.print("=" * 60)

    result = compute(str(config.SILVER_DIR), str(config.GOLD_DIR))

    output_path = Path(result["output"])
    if output_path.exists():
        with open(output_path) as f:
            saved = json.load(f)

        table = Table(title="Premium Adequacy by Segment")
        table.add_column("State")
        table.add_column("Zone")
        table.add_column("Year")
        table.add_column("Claims", justify="right")
        table.add_column("Premium", justify="right")
        table.add_column("Claims Paid", justify="right")
        table.add_column("Ratio", justify="right")
        table.add_column("Status")

        for r in saved["records"]:
            status_color = {"Adequate": "green", "Monitor": "yellow",
                          "Underpriced": "red", "Overpriced": "cyan"
                          }.get(r["pricing_status"], "white")

            ratio_str = f"{r['adequacy_ratio']:.2f}" if r["adequacy_ratio"] != float("inf") else "N/A"

            table.add_row(
                r["state"], r["rated_flood_zone"], str(r["year"]),
                str(r["claim_count"]),
                f"${r['total_premium_collected']:,.0f}",
                f"${r['total_claims_paid']:,.0f}",
                ratio_str,
                f"[{status_color}]{r['pricing_status']}[/{status_color}]",
            )

        console.print(table)

    console.print(f"\n[bold green][OK] Premium Adequacy: {result['records']} segments[/bold green]")


if __name__ == "__main__":
    main()
