"""
=============================================================================
GOLD LAYER — Flood Insurance Risk Scoring Engine
=============================================================================

The Gold layer contains BUSINESS-READY aggregates and computed metrics.
This module implements the composite risk scoring model that combines
multiple risk factors into a single, interpretable score (0-100).

Risk Score Components (weights defined by insurance SMEs):
  1. Flood Zone Risk         (40%) — Base risk from FEMA flood zone designation
  2. Elevation Risk          (30%) — How the building sits relative to BFE
  3. Loss History            (20%) — Prior claims and repetitive loss status
  4. Community Mitigation    (10%) — CRS participation and local flood management

Each component produces a 0-100 subscore. The weighted sum produces the
composite risk score. Higher score = higher flood risk.

DCAT Context:
  Each Gold table is a dcat:Dataset with dct:description, dcat:theme,
  and dct:accrualPeriodicity metadata. The risk score is a skos:Concept
  in the Semantic Layer's controlled vocabulary.

Execution:
  python -m gold.risk_scoring_engine
=============================================================================
"""

from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum

from rich.console import Console
from rich.table import Table

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import config
from config.code_mappings import (
    FLOOD_ZONE_MAPPING, OCCUPANCY_TYPE_MAPPING,
    BASEMENT_TYPE_MAPPING, CRS_CLASS_MAPPING
)

console = Console()


# ---------------------------------------------------------------------------
# Risk Band Classification
# ---------------------------------------------------------------------------
class RiskBand(str, Enum):
    """Standardized risk bands for insurance underwriting."""
    VERY_LOW = "Very Low"       # 0-15
    LOW = "Low"                 # 16-30
    MODERATE = "Moderate"       # 31-50
    HIGH = "High"               # 51-70
    VERY_HIGH = "Very High"     # 71-85
    EXTREME = "Extreme"         # 86-100

    @classmethod
    def from_score(cls, score: float) -> "RiskBand":
        if score <= 15:
            return cls.VERY_LOW
        elif score <= 30:
            return cls.LOW
        elif score <= 50:
            return cls.MODERATE
        elif score <= 70:
            return cls.HIGH
        elif score <= 85:
            return cls.VERY_HIGH
        return cls.EXTREME


# ---------------------------------------------------------------------------
# Scoring Components
# ---------------------------------------------------------------------------
@dataclass
class RiskScoreComponents:
    """Breakdown of a composite risk score into its components."""
    flood_zone_score: float      # 0-100, weight 40%
    elevation_score: float        # 0-100, weight 30%
    loss_history_score: float     # 0-100, weight 20%
    community_mitigation_score: float  # 0-100, weight 10%

    @property
    def composite_score(self) -> float:
        """Weighted composite risk score (0-100)."""
        return (
            self.flood_zone_score * 0.40 +
            self.elevation_score * 0.30 +
            self.loss_history_score * 0.20 +
            self.community_mitigation_score * 0.10
        )

    @property
    def risk_band(self) -> RiskBand:
        return RiskBand.from_score(self.composite_score)


@dataclass
class PropertyRiskProfile:
    """Complete risk assessment for a single property."""
    property_id: str
    state: str
    county: str
    flood_zone: str
    occupancy_type: int
    bfe: Optional[float]
    lowest_floor_elevation: Optional[float]
    elevation_difference: Optional[float]
    basement_type: Optional[int]
    total_losses: int
    is_repetitive_loss: bool
    is_severe_repetitive_loss: bool
    crs_class: Optional[int]
    construction_year: Optional[int]
    post_firm: Optional[bool]

    # Computed
    score_components: Optional[RiskScoreComponents] = None
    composite_risk_score: Optional[float] = None
    risk_band: Optional[RiskBand] = None


# ---------------------------------------------------------------------------
# Risk Scoring Engine
# ---------------------------------------------------------------------------
class RiskScoringEngine:
    """
    Computes composite flood risk scores for individual properties or
    aggregated portfolios.

    All scoring logic is transparent and explainable — critical for
    insurance underwriting where rate decisions must be defensible.
    """

    # Flood zone base risk scores (0-100)
    # Source: config.business.flood_zone_risk_scores
    # These can be overridden per SME review

    @classmethod
    def score_flood_zone(cls, flood_zone: str) -> float:
        """
        Score the base risk from the FEMA flood zone.

        Returns 0-100 where:
          100 = Coastal velocity zone (VE, V1-V30) — highest risk
          80  = AE, A zones — high risk with determined BFE
          50  = A99 — protected by flood control
          40  = AR zones — temporarily increased risk
          20  = D zone — undetermined hazard
          10  = X, B, C zones — moderate to low risk
        """
        zone = str(flood_zone).upper().strip()
        return float(config.business.flood_zone_risk_scores.get(zone, 30))

    @classmethod
    def score_elevation(cls, elevation_difference: Optional[float],
                        basement_type: Optional[int]) -> float:
        """
        Score elevation-related risk.

        elevation_difference = lowest_floor_elevation - BFE
          > 0  = Floor ABOVE BFE (good — lower risk)
          = 0  = Floor AT BFE (neutral)
          < 0  = Floor BELOW BFE (bad — higher risk)
          9999 = Not reported (penalized moderately)

        basement_type adds risk for subgrade spaces:
          0 = Slab on grade (no penalty)
          1 = Finished basement (heavy penalty — living space below BFE)
          2 = Unfinished basement (penalty)
          3 = Crawlspace above grade (minor penalty)
          4 = Subgrade crawlspace (heavy penalty)
        """
        # Elevation component (0-100 scale)
        if elevation_difference is None or elevation_difference == 9999:
            elev_score = 60.0  # Unknown — moderate penalty
        elif elevation_difference >= 5:
            elev_score = 0.0   # 5+ ft above BFE — excellent
        elif elevation_difference >= 2:
            elev_score = 15.0  # 2-5 ft above BFE — good
        elif elevation_difference >= 0:
            elev_score = 35.0  # At or slightly above BFE — acceptable
        elif elevation_difference >= -2:
            elev_score = 60.0  # 0-2 ft below BFE — concerning
        elif elevation_difference >= -5:
            elev_score = 80.0  # 2-5 ft below BFE — high risk
        else:
            elev_score = 95.0  # >5 ft below BFE — extreme risk

        # Basement modifier (+0 to +30 penalty)
        basement_penalty = {0: 0, 3: 10, 2: 20, 1: 30, 4: 30}
        penalty = basement_penalty.get(basement_type or 0, 15)

        return min(100.0, elev_score + penalty * 0.3)

    @classmethod
    def score_loss_history(cls, total_losses: int, is_rl: bool,
                           is_srl: bool) -> float:
        """
        Score based on historical claims and repetitive loss status.

        RL = Repetitive Loss (2+ claims)
        SRL = Severe Repetitive Loss (4+ claims or 2+ cumulatively > building value)
        """
        if is_srl:
            return 100.0  # Severe repetitive loss — maximum risk
        if is_rl:
            return 85.0   # Repetitive loss — very high risk
        if total_losses >= 3:
            return 75.0
        if total_losses == 2:
            return 55.0
        if total_losses == 1:
            return 25.0
        return 0.0  # No loss history

    @classmethod
    def score_community_mitigation(cls, crs_class: Optional[int]) -> float:
        """
        Score based on community flood mitigation efforts.

        CRS Class 1 = Best mitigation = Lowest added risk
        CRS Class 10 = No CRS participation = Highest added risk

        The score is INVERTED: better CRS class = lower risk score.
        """
        if crs_class is None:
            return 50.0  # Unknown — moderate

        # CRS Class 1 -> 0, Class 10 -> 100
        return (crs_class - 1) * (100.0 / 9.0)

    @classmethod
    def assess_property(cls, profile: PropertyRiskProfile) -> PropertyRiskProfile:
        """
        Compute the complete risk assessment for a property.

        This is the main entry point — call this with a populated
        PropertyRiskProfile and it returns the profile with scores.
        """
        components = RiskScoreComponents(
            flood_zone_score=cls.score_flood_zone(profile.flood_zone),
            elevation_score=cls.score_elevation(
                profile.elevation_difference, profile.basement_type),
            loss_history_score=cls.score_loss_history(
                profile.total_losses, profile.is_repetitive_loss,
                profile.is_severe_repetitive_loss),
            community_mitigation_score=cls.score_community_mitigation(profile.crs_class),
        )

        profile.score_components = components
        profile.composite_risk_score = components.composite_score
        profile.risk_band = components.risk_band

        return profile

    @classmethod
    def assess_portfolio(cls, properties: List[PropertyRiskProfile]) -> Dict[str, Any]:
        """
        Aggregate risk assessment across a portfolio of properties.

        Returns portfolio-level statistics:
          - Average risk score
          - Risk band distribution
          - Top risk drivers
          - Concentration analysis
        """
        scored = [cls.assess_property(p) for p in properties]

        if not scored:
            return {"error": "No properties to assess"}

        scores = [p.composite_risk_score for p in scored if p.composite_risk_score is not None]
        bands = [p.risk_band.value for p in scored if p.risk_band]

        from collections import Counter
        band_dist = dict(Counter(bands))

        # Average component scores to identify top risk driver
        avg_flood_zone = sum(p.score_components.flood_zone_score for p in scored if p.score_components) / len(scored)
        avg_elevation = sum(p.score_components.elevation_score for p in scored if p.score_components) / len(scored)
        avg_loss = sum(p.score_components.loss_history_score for p in scored if p.score_components) / len(scored)
        avg_community = sum(p.score_components.community_mitigation_score for p in scored if p.score_components) / len(scored)

        # Identify primary risk driver
        drivers = {
            "Flood Zone Risk": avg_flood_zone,
            "Elevation Risk": avg_elevation,
            "Loss History": avg_loss,
            "Community Mitigation": avg_community,
        }
        primary_driver = max(drivers, key=drivers.get)

        return {
            "portfolio_size": len(scored),
            "average_risk_score": round(sum(scores) / len(scores), 1),
            "median_risk_score": round(sorted(scores)[len(scores)//2], 1),
            "risk_band_distribution": band_dist,
            "average_component_scores": {
                "flood_zone_risk": round(avg_flood_zone, 1),
                "elevation_risk": round(avg_elevation, 1),
                "loss_history": round(avg_loss, 1),
                "community_mitigation": round(avg_community, 1),
            },
            "primary_risk_driver": primary_driver,
            "high_risk_count": sum(1 for s in scores if s >= 70),
            "extreme_risk_count": sum(1 for s in scores if s >= 85),
        }


# ---------------------------------------------------------------------------
# Demonstration
# ---------------------------------------------------------------------------
def main():
    console.print("\n[bold cyan]GOLD LAYER — Risk Scoring Engine[/bold cyan]")
    console.print("=" * 60)

    # Sample property portfolio
    properties = [
        PropertyRiskProfile(
            property_id="PROP-001", state="FL", county="Miami-Dade",
            flood_zone="VE", occupancy_type=1,
            bfe=12.0, lowest_floor_elevation=14.0, elevation_difference=2.0,
            basement_type=3, total_losses=0,
            is_repetitive_loss=False, is_severe_repetitive_loss=False,
            crs_class=5, construction_year=2010, post_firm=True,
        ),
        PropertyRiskProfile(
            property_id="PROP-002", state="LA", county="Orleans",
            flood_zone="AE", occupancy_type=1,
            bfe=8.0, lowest_floor_elevation=5.0, elevation_difference=-3.0,
            basement_type=2, total_losses=3,
            is_repetitive_loss=True, is_severe_repetitive_loss=False,
            crs_class=7, construction_year=1950, post_firm=False,
        ),
        PropertyRiskProfile(
            property_id="PROP-003", state="TX", county="Harris",
            flood_zone="X", occupancy_type=3,
            bfe=None, lowest_floor_elevation=50.0, elevation_difference=10.0,
            basement_type=0, total_losses=0,
            is_repetitive_loss=False, is_severe_repetitive_loss=False,
            crs_class=3, construction_year=2020, post_firm=True,
        ),
        PropertyRiskProfile(
            property_id="PROP-004", state="NJ", county="Ocean",
            flood_zone="VE", occupancy_type=1,
            bfe=15.0, lowest_floor_elevation=11.0, elevation_difference=-4.0,
            basement_type=1, total_losses=5,
            is_repetitive_loss=True, is_severe_repetitive_loss=True,
            crs_class=10, construction_year=1965, post_firm=False,
        ),
    ]

    # Score each property
    table = Table(title="Property Risk Assessment")
    table.add_column("Property", style="cyan")
    table.add_column("Flood Zone", style="yellow")
    table.add_column("Elev Diff", justify="right")
    table.add_column("Losses", justify="right")
    table.add_column("CRS", justify="right")
    table.add_column("Risk Score", style="bold", justify="right")
    table.add_column("Risk Band", style="bold")

    for prop in properties:
        scored = RiskScoringEngine.assess_property(prop)
        band_color = {
            "Very Low": "green", "Low": "green",
            "Moderate": "yellow", "High": "yellow",
            "Very High": "red", "Extreme": "red"
        }.get(scored.risk_band.value if scored.risk_band else "", "white")

        table.add_row(
            scored.property_id,
            scored.flood_zone,
            f"{scored.elevation_difference:+}" if scored.elevation_difference else "N/A",
            str(scored.total_losses),
            str(scored.crs_class or "N/A"),
            f"{scored.composite_risk_score:.0f}" if scored.composite_risk_score else "N/A",
            f"[{band_color}]{scored.risk_band.value if scored.risk_band else 'N/A'}[/{band_color}]",
        )

    console.print(table)

    # Portfolio assessment
    portfolio = RiskScoringEngine.assess_portfolio(properties)
    console.print(f"\n[bold]Portfolio Summary:[/bold]")
    console.print(f"  Properties:         {portfolio['portfolio_size']}")
    console.print(f"  Average Risk Score: {portfolio['average_risk_score']}/100")
    console.print(f"  Primary Driver:     [bold yellow]{portfolio['primary_risk_driver']}[/bold yellow]")
    console.print(f"  High Risk (70+):    {portfolio['high_risk_count']} properties")
    console.print(f"  Extreme Risk (85+): {portfolio['extreme_risk_count']} properties")

    console.print(f"\n  Risk Band Distribution:")
    for band, count in portfolio["risk_band_distribution"].items():
        bar = "#" * count
        console.print(f"    {band:<15} {bar} ({count})")

    console.print(f"\n  Component Averages:")
    for comp, score in portfolio["average_component_scores"].items():
        bar = "#" * int(score / 2)
        console.print(f"    {comp:<25} {bar} {score}/100")

    console.print("\n[bold green]Risk Scoring Engine — Ready[/bold green]")


if __name__ == "__main__":
    main()
