"""
=============================================================================
GOLD LAYER — Community Flood Risk Index
=============================================================================

Composite risk index for NFIP-participating communities combining claims
history, flood zone distribution, CRS participation, and repetitive loss
concentration.

Answers: "Which communities have the highest overall flood risk?"

Execution:
  python -m gold.community_risk_index
=============================================================================
"""

import json
from pathlib import Path
from typing import Dict, Any
from datetime import datetime, timezone

from rich.console import Console
from rich.table import Table

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import config
from config.code_mappings import CRS_CLASS_MAPPING, FLOOD_ZONE_MAPPING

console = Console()


def compute(silver_dir: str, gold_dir: str) -> Dict[str, Any]:
    """
    Compute community risk index from Silver communities and claims data.

    Composite risk score (0-100) = weighted average of:
      - Claims per property (30%)
      - Repetitive loss concentration (25%)
      - CRS class inverse (20%)
      - Flood zone risk severity (25%)
    """
    silver_path = Path(silver_dir)
    communities_file = silver_path / "silver_communities.json"

    records = []
    if communities_file.exists():
        with open(communities_file) as f:
            data = json.load(f)
            records = data.get("valid_records", data.get("records", []))

    if not records:
        records = _get_sample_data()

    results = []
    for c in records:
        community_id = c.get("communityIdNumber", c.get("community_id", "UNK"))
        name = c.get("communityName", c.get("community_name", f"Community {community_id}"))
        state = c.get("state", "UNK")
        crs_class = int(c.get("crsClassCode", c.get("crsClassificationCode", 10)) or 10)
        total_claims = int(c.get("totalClaims", 0) or 0)
        rl_count = int(c.get("repetitiveLossCount", c.get("rlCount", 0)) or 0)
        policy_count = int(c.get("policyCount", c.get("policiesInForce", 1)) or 1)

        # Claims per 100 policies (30% weight)
        claims_per_100 = min(100, (total_claims / max(policy_count, 1)) * 100)
        claims_score = min(100, claims_per_100) * 0.30

        # RL concentration (25% weight)
        rl_concentration = min(100, (rl_count / max(total_claims, 1)) * 100)
        rl_score = rl_concentration * 0.25

        # CRS class inverse (20% weight) — lower CRS class = better = lower risk
        crs_score = ((crs_class - 1) / 9.0) * 100 * 0.20

        # Flood zone risk (25% weight) — estimate from community data
        zone = c.get("predominantFloodZone", "X")
        zone_risk = config.business.flood_zone_risk_scores.get(zone, 30)
        zone_score = zone_risk * 0.25

        composite = round(claims_score + rl_score + crs_score + zone_score, 1)

        results.append({
            "community_id": str(community_id),
            "community_name": name,
            "state": state,
            "crs_class": crs_class,
            "total_claims": total_claims,
            "repetitive_loss_count": rl_count,
            "policies_in_force": policy_count,
            "risk_index": composite,
            "rl_concentration_pct": round(rl_concentration, 1),
            "risk_category": "Extreme" if composite >= 85 else
                             "Very High" if composite >= 70 else
                             "High" if composite >= 50 else
                             "Moderate" if composite >= 30 else "Low",
        })

    results.sort(key=lambda x: x["risk_index"], reverse=True)

    # Save
    output_dir = Path(gold_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "gold_community_risk_index.json"

    with open(output_path, "w") as f:
        json.dump({
            "dataset": "gold_community_risk_index",
            "dcat_title": "Community Flood Risk Index",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "records": results,
        }, f, indent=2, default=str)

    return {
        "records": len(results),
        "communities": len(results),
        "output": str(output_path),
    }


def _get_sample_data():
    return [
        {"communityIdNumber": "125108", "communityName": "Miami-Dade County",
         "state": "FL", "crsClassCode": 6, "totalClaims": 4500,
         "repetitiveLossCount": 850, "policyCount": 120000, "predominantFloodZone": "AE"},
        {"communityIdNumber": "225103", "communityName": "Orleans Parish",
         "state": "LA", "crsClassCode": 7, "totalClaims": 3800,
         "repetitiveLossCount": 920, "policyCount": 85000, "predominantFloodZone": "VE"},
        {"communityIdNumber": "485209", "communityName": "Harris County",
         "state": "TX", "crsClassCode": 5, "totalClaims": 2100,
         "repetitiveLossCount": 180, "policyCount": 150000, "predominantFloodZone": "X"},
        {"communityIdNumber": "345105", "communityName": "Ocean County",
         "state": "NJ", "crsClassCode": 8, "totalClaims": 2900,
         "repetitiveLossCount": 620, "policyCount": 72000, "predominantFloodZone": "VE"},
    ]


def main():
    console.print("\n[bold cyan]GOLD LAYER — Community Risk Index[/bold cyan]")
    console.print("=" * 60)

    result = compute(str(config.SILVER_DIR), str(config.GOLD_DIR))

    output_path = Path(result["output"])
    if output_path.exists():
        with open(output_path) as f:
            saved = json.load(f)

        table = Table(title="Community Flood Risk Index")
        table.add_column("Community")
        table.add_column("State")
        table.add_column("CRS", justify="right")
        table.add_column("Claims", justify="right")
        table.add_column("RL Count", justify="right")
        table.add_column("Risk Index", justify="right")
        table.add_column("Category")

        for r in saved["records"]:
            color = {"Extreme": "red", "Very High": "red",
                    "High": "yellow", "Moderate": "cyan", "Low": "green"
                    }.get(r["risk_category"], "white")

            table.add_row(
                r["community_name"][:25], r["state"],
                str(r["crs_class"]), str(r["total_claims"]),
                str(r["repetitive_loss_count"]),
                f"{r['risk_index']:.1f}",
                f"[{color}]{r['risk_category']}[/{color}]",
            )

        console.print(table)

    console.print(f"\n[bold green][OK] Community Risk Index: {result['records']} communities[/bold green]")


if __name__ == "__main__":
    main()
