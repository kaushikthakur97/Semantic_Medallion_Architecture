"""Gold layer — Business aggregate computations and KPIs."""
from gold.risk_scoring_engine import RiskScoringEngine, RiskBand, PropertyRiskProfile
from gold.claim_summary import compute as compute_claim_summary
from gold.loss_ratio_analysis import compute as compute_loss_ratio
from gold.repetitive_loss_hotspots import compute as compute_repetitive_loss
from gold.community_risk_index import compute as compute_community_risk
from gold.severity_trends import compute as compute_severity_trends
from gold.building_risk_profile import compute as compute_building_risk
from gold.policy_penetration import compute as compute_policy_penetration
from gold.premium_adequacy import compute as compute_premium_adequacy
from gold.flood_risk_by_zone import compute as compute_flood_risk

__all__ = [
    "RiskScoringEngine", "RiskBand", "PropertyRiskProfile",
    "compute_claim_summary", "compute_loss_ratio",
    "compute_repetitive_loss", "compute_community_risk",
    "compute_severity_trends", "compute_building_risk",
    "compute_policy_penetration", "compute_premium_adequacy",
    "compute_flood_risk",
]
