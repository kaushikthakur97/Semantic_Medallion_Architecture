"""
=============================================================================
TESTS — Gold Layer Metrics and Risk Scoring
=============================================================================

Tests for business KPI computation: Risk Scoring Engine, Loss Ratio,
Claim Summary aggregations, and metric formula validation.

Run with: pytest tests/test_gold_metrics.py -v
=============================================================================
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from gold.risk_scoring_engine import (
    RiskScoringEngine, RiskBand, RiskScoreComponents,
    PropertyRiskProfile
)


# ---------------------------------------------------------------------------
# RiskBand Tests
# ---------------------------------------------------------------------------

class TestRiskBand:
    """Tests for risk band classification."""

    def test_very_low(self):
        assert RiskBand.from_score(10) == RiskBand.VERY_LOW
        assert RiskBand.from_score(15) == RiskBand.VERY_LOW

    def test_low(self):
        assert RiskBand.from_score(20) == RiskBand.LOW
        assert RiskBand.from_score(30) == RiskBand.LOW

    def test_moderate(self):
        assert RiskBand.from_score(40) == RiskBand.MODERATE
        assert RiskBand.from_score(50) == RiskBand.MODERATE

    def test_high(self):
        assert RiskBand.from_score(60) == RiskBand.HIGH
        assert RiskBand.from_score(70) == RiskBand.HIGH

    def test_very_high(self):
        assert RiskBand.from_score(80) == RiskBand.VERY_HIGH
        assert RiskBand.from_score(85) == RiskBand.VERY_HIGH

    def test_extreme(self):
        assert RiskBand.from_score(90) == RiskBand.EXTREME
        assert RiskBand.from_score(100) == RiskBand.EXTREME

    def test_boundary_zero(self):
        assert RiskBand.from_score(0) == RiskBand.VERY_LOW


# ---------------------------------------------------------------------------
# Risk Scoring Engine Tests
# ---------------------------------------------------------------------------

class TestRiskScoringEngine:
    """Tests for the composite risk scoring engine."""

    def test_score_flood_zone_coastal(self):
        score = RiskScoringEngine.score_flood_zone("VE")
        assert score == 100  # Highest risk

    def test_score_flood_zone_moderate(self):
        score = RiskScoringEngine.score_flood_zone("X")
        assert score == 10  # Lowest risk mapped zone

    def test_score_flood_zone_unknown(self):
        score = RiskScoringEngine.score_flood_zone("ZZ")
        assert score == 30  # Default for unknown zones

    def test_score_flood_zone_case_insensitive(self):
        score_upper = RiskScoringEngine.score_flood_zone("VE")
        score_lower = RiskScoringEngine.score_flood_zone("ve")
        assert score_upper == score_lower

    def test_score_elevation_above_bfe(self):
        """Floor above BFE = low risk."""
        score = RiskScoringEngine.score_elevation(5.0, None)
        assert score < 20  # Low risk

    def test_score_elevation_below_bfe(self):
        """Floor below BFE = high risk."""
        score = RiskScoringEngine.score_elevation(-4.0, None)
        assert score > 70  # High risk

    def test_score_elevation_not_reported(self):
        """9999 sentinel = moderate penalty."""
        score = RiskScoringEngine.score_elevation(9999, None)
        assert score == 60.0  # Moderate unknown penalty

    def test_score_elevation_with_basement_penalty(self):
        """Finished basement adds risk."""
        score_no_basement = RiskScoringEngine.score_elevation(0.0, 0)
        score_finished_basement = RiskScoringEngine.score_elevation(0.0, 1)
        assert score_finished_basement > score_no_basement

    def test_score_loss_history_none(self):
        score = RiskScoringEngine.score_loss_history(0, False, False)
        assert score == 0.0

    def test_score_loss_history_single(self):
        score = RiskScoringEngine.score_loss_history(1, False, False)
        assert score == 25.0

    def test_score_loss_history_repetitive(self):
        score = RiskScoringEngine.score_loss_history(2, True, False)
        assert score == 85.0

    def test_score_loss_history_severe_repetitive(self):
        score = RiskScoringEngine.score_loss_history(5, True, True)
        assert score == 100.0  # SRL = maximum

    def test_score_community_mitigation_best(self):
        """CRS Class 1 = best mitigation = lowest risk."""
        score = RiskScoringEngine.score_community_mitigation(1)
        assert score < 10

    def test_score_community_mitigation_worst(self):
        """CRS Class 10 = no CRS = highest risk."""
        score = RiskScoringEngine.score_community_mitigation(10)
        assert score > 90

    def test_score_community_mitigation_unknown(self):
        score = RiskScoringEngine.score_community_mitigation(None)
        assert score == 50.0

    # ---- Property Assessment Tests ----

    def test_assess_low_risk_property(self):
        profile = PropertyRiskProfile(
            property_id="TEST-001", state="FL", county="Orange",
            flood_zone="AH", occupancy_type=1,
            bfe=8.0, lowest_floor_elevation=10.0, elevation_difference=2.0,
            basement_type=0, total_losses=1,
            is_repetitive_loss=False, is_severe_repetitive_loss=False,
            crs_class=5, construction_year=2015, post_firm=True,
        )
        scored = RiskScoringEngine.assess_property(profile)

        assert scored.composite_risk_score is not None
        assert 15 < scored.composite_risk_score <= 50  # Low-to-moderate risk
        assert scored.risk_band in (RiskBand.LOW, RiskBand.MODERATE)
        assert scored.score_components is not None

    def test_assess_high_risk_property(self):
        profile = PropertyRiskProfile(
            property_id="TEST-002", state="NJ", county="Ocean",
            flood_zone="VE", occupancy_type=1,
            bfe=15.0, lowest_floor_elevation=11.0, elevation_difference=-4.0,
            basement_type=1, total_losses=5,
            is_repetitive_loss=True, is_severe_repetitive_loss=True,
            crs_class=10, construction_year=1965, post_firm=False,
        )
        scored = RiskScoringEngine.assess_property(profile)

        assert scored.composite_risk_score is not None
        assert scored.composite_risk_score > 70  # High risk
        assert scored.risk_band in (RiskBand.HIGH, RiskBand.VERY_HIGH, RiskBand.EXTREME)

    def test_composite_score_weighting(self):
        """Verify that composite score follows the defined weight formula."""
        components = RiskScoreComponents(
            flood_zone_score=100.0,
            elevation_score=50.0,
            loss_history_score=25.0,
            community_mitigation_score=10.0,
        )

        expected = 100.0 * 0.40 + 50.0 * 0.30 + 25.0 * 0.20 + 10.0 * 0.10
        assert abs(components.composite_score - expected) < 0.01
        # Verify it's 40 + 15 + 5 + 1 = 61
        assert 60.0 < components.composite_score < 62.0

    def test_composite_score_bounds(self):
        """Verify composite score is always 0-100."""
        # Test all-zero
        zero_components = RiskScoreComponents(
            flood_zone_score=0, elevation_score=0,
            loss_history_score=0, community_mitigation_score=0
        )
        assert 0 <= zero_components.composite_score <= 100

        # Test all-max
        max_components = RiskScoreComponents(
            flood_zone_score=100, elevation_score=100,
            loss_history_score=100, community_mitigation_score=100
        )
        assert 0 <= max_components.composite_score <= 100

    # ---- Portfolio Assessment Tests ----

    def test_assess_portfolio(self):
        properties = [
            PropertyRiskProfile(
                property_id=f"TEST-{i:03d}", state="FL", county="Miami-Dade",
                flood_zone="AE", occupancy_type=1,
                bfe=10.0, lowest_floor_elevation=12.0, elevation_difference=2.0,
                basement_type=0, total_losses=i, is_repetitive_loss=i>=2,
                is_severe_repetitive_loss=i>=4, crs_class=5,
                construction_year=2000, post_firm=True,
            )
            for i in range(3)
        ]

        portfolio = RiskScoringEngine.assess_portfolio(properties)

        assert portfolio is not None
        assert "portfolio_size" in portfolio
        assert portfolio["portfolio_size"] == 3
        assert "average_risk_score" in portfolio
        assert "risk_band_distribution" in portfolio
        assert "primary_risk_driver" in portfolio
        assert isinstance(portfolio["average_risk_score"], (int, float))

    def test_empty_portfolio(self):
        portfolio = RiskScoringEngine.assess_portfolio([])
        assert "error" in portfolio


# ---------------------------------------------------------------------------
# RiskScoreComponents Tests
# ---------------------------------------------------------------------------

class TestRiskScoreComponents:
    """Tests for the RiskScoreComponents dataclass."""

    def test_composite_score_formula(self):
        """Verify the exact weighted formula."""
        comp = RiskScoreComponents(
            flood_zone_score=80,
            elevation_score=60,
            loss_history_score=85,
            community_mitigation_score=50,
        )

        expected = 80*0.40 + 60*0.30 + 85*0.20 + 50*0.10
        assert abs(comp.composite_score - expected) < 0.01

    def test_risk_band_from_components(self):
        comp = RiskScoreComponents(
            flood_zone_score=90,
            elevation_score=80,
            loss_history_score=85,
            community_mitigation_score=70,
        )
        assert comp.risk_band in (RiskBand.VERY_HIGH, RiskBand.EXTREME)


# ---------------------------------------------------------------------------
# Run tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
