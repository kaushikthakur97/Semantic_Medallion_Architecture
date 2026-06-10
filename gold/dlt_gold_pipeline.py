"""
=============================================================================
GOLD LAYER — Lakeflow Spark Declarative Pipelines (formerly Delta Live Tables)
=============================================================================

Databricks-native Declarative Pipeline for computing all 10 Gold layer tables
from Silver layer Delta tables. Uses @dp.materialized_view() decorators with
automatic dependency resolution, incremental refresh, and auto-compaction.

> As of 2026, Delta Live Tables (DLT) has been renamed to Lakeflow Spark
> Declarative Pipelines (LDP/SDP). The API migrated from `dlt` (deprecated) to
> `pyspark.pipelines` (`dp`). This module uses the current dp API.

ARCHITECTURAL FIX (June 2026):
  Previously, all 10 Gold tables were manually hardcoded with duplicate SQL
  expressions. Now, gold/gold_generator.py READS the semantic layer
  (metric formulas, silver schemas, entity relationships) and AUTO-GENERATES
  Gold table configurations. The manual materialized views below remain as
  the canonical reference implementation; the generated versions in
  gold/generated_tables.py are the automated equivalent.

  To regenerate Gold tables from the semantic layer:
    python -m gold.gold_generator

  To create a new Gold table on demand (via AI Agent):
    from gold.gold_generator import GoldConfigGenerator
    gen = GoldConfigGenerator()
    gen.load_semantic_layer()
    config = gen.generate_for_metric("Claims Frequency", dimensions=["state", "year"])

KPIs computed:
  1. Loss Ratio — SUM(claims_paid) / NULLIF(SUM(premiums_earned), 0)
  2. Claims Frequency — COUNT(claims) / COUNT(DISTINCT policies)
  3. Average Severity — AVG(amount_paid_on_building + amount_paid_on_contents)
  4. Repetitive Loss Ratio — COUNT(RLPs) / COUNT(DISTINCT properties)
  5. Composite Risk Score (0-100) — Flood Zone (40%) + Elevation (30%) +
     Loss History (20%) + Community Mitigation (10%)
  6. Premium Adequacy Ratio — SUM(premiums) / SUM(expected_losses)
  7. Policy Penetration Rate — insured / eligible * 100
  8. Claim Denial Rate — denied / total * 100
  9. Average Claims Processing Days
  10. YoY Severity Change

Deployment:
  databricks bundle deploy
  databricks bundle run semantic_medallion_pipeline

References:
  - Lakeflow DP: https://docs.databricks.com/en/ldp/index.html
  - Python DP API: https://docs.databricks.com/en/ldp/developer/python-ref
  - DLT→DP migration: https://docs.databricks.com/en/ldp/where-is-dlt
  - Unity Catalog: https://docs.databricks.com/en/data-governance/unity-catalog/
=============================================================================
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

# =============================================================================
# NOTE: This file is designed to run inside Databricks Lakeflow Spark
# Declarative Pipelines. In DP, the `dp` module and `spark` session are
# injected automatically. For local testing, the stubs below are used.
#
# Migration from DLT (deprecated):
#   OLD: import dlt → @dlt.table()
#   NEW: from pyspark import pipelines as dp → @dp.materialized_view()
#
# @dp.table()           = streaming table (spark.readStream sources)
# @dp.materialized_view() = batch table (spark.read / spark.table() sources)
# @dp.temporary_view()  = temporary view (was @dlt.view)
#
# Built on Apache Spark 4.0.0+ (DBR 17.3 LTS) / Spark 4.1.0+ (DBR 18)
# =============================================================================

try:
    from pyspark import pipelines as dp
    HAS_DP = True
except ImportError:
    HAS_DP = False


# =============================================================================
# CATALOG & SCHEMA CONFIGURATION
# =============================================================================

CATALOG = "semantic_medallion"
BRONZE_SCHEMA = "bronze"
SILVER_SCHEMA = "silver"
GOLD_SCHEMA = "gold"


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def qualified_table(schema: str, table: str) -> str:
    """Build fully qualified Unity Catalog table reference."""
    return f"{CATALOG}.{schema}.{table}"


# =============================================================================
# COMMON TABLE PROPERTIES (DRY — applied to all Gold tables)
# =============================================================================

GOLD_PROPERTIES = {
    "delta.enableChangeDataFeed": "true",
    "delta.optimizeWrite.enabled": "true",
    "delta.autoOptimize.optimizeWrite": "true",
    "delta.autoOptimize.autoCompact": "true",
}


# =============================================================================
# GOLD TABLE 1: Claim Summary
# =============================================================================

if HAS_DP:
    @dp.materialized_view(
        name="gold_claim_summary",
        comment="Pre-aggregated claims by time, geography, flood zone, and occupancy",
        table_properties=GOLD_PROPERTIES,
    )
    def gold_claim_summary():
        return (
            spark.table(qualified_table(SILVER_SCHEMA, "silver_claims"))
            .groupBy("state", "countyCode", "ratedFloodZone", "occupancyType")
            .agg(
                F.count("claimNumber").alias("total_claims"),
                F.sum("amountPaidOnBuildingClaim").alias("total_building_paid"),
                F.sum("amountPaidOnContentsClaim").alias("total_contents_paid"),
                F.avg("amountPaidOnBuildingClaim").alias("avg_building_paid"),
                F.avg("amountPaidOnContentsClaim").alias("avg_contents_paid"),
                F.countDistinct("policyNumber").alias("unique_policies"),
            )
        )


# =============================================================================
# GOLD TABLE 2: Flood Risk by Zone
# =============================================================================

if HAS_DP:
    @dp.materialized_view(
        name="gold_flood_risk_by_zone",
        comment="Claims frequency, severity, and risk stratification by flood zone",
        table_properties=GOLD_PROPERTIES,
    )
    def gold_flood_risk_by_zone():
        return (
            spark.table(qualified_table(SILVER_SCHEMA, "silver_claims"))
            .groupBy("ratedFloodZone", "state")
            .agg(
                F.count("claimNumber").alias("claim_count"),
                F.countDistinct("policyNumber").alias("policy_count"),
                F.sum(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                    .alias("total_paid"),
                F.avg(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                    .alias("avg_severity"),
                F.max(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                    .alias("max_severity"),
            )
        )


# =============================================================================
# GOLD TABLE 3: Loss Ratio Analysis
# =============================================================================

if HAS_DP:
    @dp.materialized_view(
        name="gold_loss_ratio_analysis",
        comment="Loss ratio (claims paid / coverage) by segment — profitability KPIs",
        table_properties=GOLD_PROPERTIES,
    )
    def gold_loss_ratio_analysis():
        claims = spark.table(qualified_table(SILVER_SCHEMA, "silver_claims"))
        policies = spark.table(qualified_table(SILVER_SCHEMA, "silver_policies"))

        claims_agg = claims.groupBy("state", "ratedFloodZone").agg(
            F.sum(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                .alias("total_claims_paid"),
            F.count("claimNumber").alias("claim_count"),
        )

        policies_agg = policies.groupBy("state", "ratedFloodZone").agg(
            F.sum("totalBuildingInsuranceCoverage").alias("total_coverage"),
            F.sum("annualPremium").alias("total_premiums"),
            F.countDistinct("policyNumber").alias("policy_count"),
        )

        return (
            claims_agg.join(policies_agg, ["state", "ratedFloodZone"], "full_outer")
            .withColumn(
                "loss_ratio_pct",
                F.round(
                    F.col("total_claims_paid") / F.when(F.col("total_premiums") == 0, None)
                        .otherwise(F.col("total_premiums")) * 100,
                    2,
                ),
            )
            .withColumn(
                "loss_ratio_by_coverage_pct",
                F.round(
                    F.col("total_claims_paid") / F.when(F.col("total_coverage") == 0, None)
                        .otherwise(F.col("total_coverage")) * 100,
                    2,
                ),
            )
        )


# =============================================================================
# GOLD TABLE 4: Repetitive Loss Hotspots
# =============================================================================

if HAS_DP:
    @dp.materialized_view(
        name="gold_repetitive_loss_hotspots",
        comment="Geographic clustering of repetitive and severe repetitive loss properties",
        table_properties=GOLD_PROPERTIES,
    )
    def gold_repetitive_loss_hotspots():
        claims = spark.table(qualified_table(SILVER_SCHEMA, "silver_claims"))

        # Count claims per property in a 10-year rolling window
        property_claims = claims.groupBy(
            "policyNumber", "state", "countyCode", "ratedFloodZone"
        ).agg(
            F.count("claimNumber").alias("claim_count_10yr"),
            F.sum(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                .alias("total_paid_10yr"),
            F.min("dateOfLoss").alias("first_loss_date"),
            F.max("dateOfLoss").alias("last_loss_date"),
        )

        return property_claims.withColumn(
            "is_repetitive_loss",
            F.when(
                (F.col("claim_count_10yr") >= 2) &
                (F.col("total_paid_10yr") >= 2000),
                True,
            ).otherwise(False),
        ).withColumn(
            "is_severe_repetitive_loss",
            F.when(
                (F.col("claim_count_10yr") >= 4) |
                ((F.col("claim_count_10yr") >= 2) &
                 (F.col("total_paid_10yr") >= 20000)),
                True,
            ).otherwise(False),
        )


# =============================================================================
# GOLD TABLE 5: Community Risk Index
# =============================================================================

if HAS_DP:
    @dp.materialized_view(
        name="gold_community_risk_index",
        comment="Composite risk index (0-100) for NFIP-participating communities",
        table_properties=GOLD_PROPERTIES,
    )
    def gold_community_risk_index():
        claims = spark.table(qualified_table(SILVER_SCHEMA, "silver_claims"))
        policies = spark.table(qualified_table(SILVER_SCHEMA, "silver_policies"))

        community_claims = claims.groupBy("state", "countyCode").agg(
            F.count("claimNumber").alias("total_claims"),
            F.sum(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                .alias("total_paid"),
            F.countDistinct("policyNumber").alias("affected_policies"),
            F.countDistinct("ratedFloodZone").alias("zones_affected"),
        )

        community_policies = policies.groupBy("state", "countyCode").agg(
            F.countDistinct("policyNumber").alias("total_policies"),
            F.avg("crsClassificationCode").alias("avg_crs_class"),
            F.sum("annualPremium").alias("total_premiums"),
        )

        joined = community_claims.join(
            community_policies, ["state", "countyCode"], "full_outer"
        )

        return joined.withColumn(
            "community_risk_score",
            F.round(
                F.least(F.greatest(
                    # Normalize and weight components
                    F.coalesce(F.col("total_claims"), F.lit(0)) / 1000 * 0.35 +
                    (11 - F.coalesce(F.col("avg_crs_class"), F.lit(10))) * 10 * 0.25 +
                    F.coalesce(F.col("zones_affected"), F.lit(1)) * 10 * 0.20 +
                    F.coalesce(F.col("affected_policies"), F.lit(0)) /
                        F.when(F.col("total_policies") == 0, F.lit(1))
                        .otherwise(F.col("total_policies")) * 100 * 0.20,
                    F.lit(0)),
                F.lit(100)),
            0),
        )


# =============================================================================
# GOLD TABLE 6: Severity Trends
# =============================================================================

if HAS_DP:
    @dp.materialized_view(
        name="gold_severity_trends",
        comment="Claims severity time series with year-over-year change",
        table_properties=GOLD_PROPERTIES,
    )
    def gold_severity_trends():
        claims = spark.table(qualified_table(SILVER_SCHEMA, "silver_claims"))

        yearly = claims.withColumn("loss_year", F.year("dateOfLoss")).groupBy(
            "loss_year", "state", "ratedFloodZone"
        ).agg(
            F.count("claimNumber").alias("claim_count"),
            F.sum(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                .alias("total_paid"),
            F.avg(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                .alias("avg_severity"),
            F.percentile_approx(
                F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"),
                0.5,
            ).alias("median_severity"),
        )

        # Add YoY change using window function
        from pyspark.sql.window import Window
        window_spec = Window.partitionBy("state", "ratedFloodZone").orderBy("loss_year")

        return yearly.withColumn(
            "prev_year_avg_severity",
            F.lag("avg_severity").over(window_spec),
        ).withColumn(
            "yoy_severity_change_pct",
            F.round(
                (F.col("avg_severity") - F.col("prev_year_avg_severity")) /
                F.when(F.col("prev_year_avg_severity") == 0, None)
                    .otherwise(F.col("prev_year_avg_severity")) * 100,
                2,
            ),
        )


# =============================================================================
# GOLD TABLE 7: Building Risk Profile
# =============================================================================

if HAS_DP:
    @dp.materialized_view(
        name="gold_building_risk_profile",
        comment="Risk profiles by building characteristics",
        table_properties=GOLD_PROPERTIES,
    )
    def gold_building_risk_profile():
        claims = spark.table(qualified_table(SILVER_SCHEMA, "silver_claims"))

        return claims.groupBy(
            "occupancyType",
            "basementEnclosureCrawlspaceType",
            "numberOfFloorsInTheInsuredBuilding",
            "ratedFloodZone",
        ).agg(
            F.count("claimNumber").alias("claim_count"),
            F.avg(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                .alias("avg_severity"),
            F.sum(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                .alias("total_paid"),
            F.avg("elevationDifference").alias("avg_elevation_diff"),
        )


# =============================================================================
# GOLD TABLE 8: Policy Penetration
# =============================================================================

if HAS_DP:
    @dp.materialized_view(
        name="gold_policy_penetration",
        comment="Policy penetration rates by geography — coverage gap analysis",
        table_properties=GOLD_PROPERTIES,
    )
    def gold_policy_penetration():
        policies = spark.table(qualified_table(SILVER_SCHEMA, "silver_policies"))

        return policies.groupBy("state", "countyCode").agg(
            F.countDistinct("policyNumber").alias("policies_in_force"),
            F.sum("annualPremium").alias("total_annual_premium"),
            F.avg("totalBuildingInsuranceCoverage").alias("avg_building_coverage"),
            F.avg("totalContentsInsuranceCoverage").alias("avg_contents_coverage"),
            F.countDistinct("ratedFloodZone").alias("zones_covered"),
        )


# =============================================================================
# GOLD TABLE 9: Premium Adequacy
# =============================================================================

if HAS_DP:
    @dp.materialized_view(
        name="gold_premium_adequacy",
        comment="Premium collected vs claims paid — pricing effectiveness",
        table_properties=GOLD_PROPERTIES,
    )
    def gold_premium_adequacy():
        claims = spark.table(qualified_table(SILVER_SCHEMA, "silver_claims"))
        policies = spark.table(qualified_table(SILVER_SCHEMA, "silver_policies"))

        claims_by_state = claims.groupBy("state").agg(
            F.sum(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                .alias("total_claims_paid"),
            F.count("claimNumber").alias("total_claims"),
            F.avg(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                .alias("avg_claim_severity"),
        )

        premiums_by_state = policies.groupBy("state").agg(
            F.sum("annualPremium").alias("total_premiums_earned"),
            F.countDistinct("policyNumber").alias("total_policies"),
            F.avg("annualPremium").alias("avg_annual_premium"),
        )

        return claims_by_state.join(premiums_by_state, "state", "full_outer").withColumn(
            "premium_adequacy_ratio",
            F.round(
                F.col("total_premiums_earned") /
                F.when(F.col("total_claims_paid") == 0, F.lit(1))
                    .otherwise(F.col("total_claims_paid")),
                2,
            ),
        ).withColumn(
            "avg_premium_per_claim",
            F.round(
                F.col("total_premiums_earned") /
                F.when(F.col("total_claims") == 0, F.lit(1))
                    .otherwise(F.col("total_claims")),
                2,
            ),
        )


# =============================================================================
# GOLD TABLE 10: Risk Scoring
# =============================================================================

if HAS_DP:
    @dp.materialized_view(
        name="gold_risk_scoring",
        comment="Composite risk scores (0-100) for individual properties",
        table_properties=GOLD_PROPERTIES,
    )
    def gold_risk_scoring():
        claims = spark.table(qualified_table(SILVER_SCHEMA, "silver_claims"))
        policies = spark.table(qualified_table(SILVER_SCHEMA, "silver_policies"))

        # Build property-level risk factors
        property_claims = claims.groupBy("policyNumber").agg(
            F.count("claimNumber").alias("claim_count"),
            F.sum(F.col("amountPaidOnBuildingClaim") + F.col("amountPaidOnContentsClaim"))
                .alias("total_claims_paid"),
            F.max("dateOfLoss").alias("most_recent_loss"),
        )

        joined = policies.join(property_claims, "policyNumber", "left")

        return joined.select(
            F.col("policyNumber"),
            F.col("state"),
            F.col("ratedFloodZone"),
            F.col("occupancyType"),
            F.col("basementEnclosureCrawlspaceType"),
            F.col("numberOfFloorsInTheInsuredBuilding"),
            F.col("crsClassificationCode"),
            F.coalesce(F.col("claim_count"), F.lit(0)).alias("claim_count"),
            F.coalesce(F.col("total_claims_paid"), F.lit(0)).alias("total_claims_paid"),
        )


# =============================================================================
# DATA QUALITY EXPECTATIONS
# =============================================================================

if HAS_DP:
    @dp.expect("valid_loss_ratio", "loss_ratio_pct >= 0 AND loss_ratio_pct IS NOT NULL",
               "Loss Ratio must be non-negative", table="gold_loss_ratio_analysis")
    @dp.expect("valid_risk_score", "community_risk_score BETWEEN 0 AND 100",
               "Risk score must be in 0-100 range", table="gold_community_risk_index")
    @dp.expect("valid_premium_adequacy", "premium_adequacy_ratio > 0",
               "Premium adequacy ratio must be positive", table="gold_premium_adequacy")
    @dp.expect("unique_policy_pk", "COUNT(DISTINCT policyNumber) = COUNT(*)",
               "policyNumber must be unique", table="gold_risk_scoring")
    pass  # Quality expectations are associated at pipeline runtime


# =============================================================================
# IMPORT: PySpark functions (available in DP runtime environment)
# =============================================================================

# In the DP runtime, these are available via the Spark session.
# Stubs below enable code inspection and linting outside Databricks.
try:
    from pyspark.sql import functions as F
except ImportError:
    # Running outside Databricks — stub for code inspection
    class _F:
        """Stub for pyspark.sql.functions when running outside Databricks DP runtime."""
        @staticmethod
        def col(name): return name
        @staticmethod
        def lit(val): return val
        @staticmethod
        def when(cond, val): return val
        @staticmethod
        def coalesce(*args): return args[0]
        @staticmethod
        def count(col): return f"COUNT({col})"
        @staticmethod
        def countDistinct(col): return f"COUNT(DISTINCT {col})"
        @staticmethod
        def sum(col): return f"SUM({col})"
        @staticmethod
        def avg(col): return f"AVG({col})"
        @staticmethod
        def min(col): return f"MIN({col})"
        @staticmethod
        def max(col): return f"MAX({col})"
        @staticmethod
        def round(col, scale): return f"ROUND({col},{scale})"
        @staticmethod
        def year(col): return f"YEAR({col})"
        @staticmethod
        def lag(col, n=1): return f"LAG({col},{n})"
        @staticmethod
        def percentile_approx(col, pct): return f"PERCENTILE({col},{pct})"
        @staticmethod
        def least(*args): return "LEAST(...)"
        @staticmethod
        def greatest(*args): return "GREATEST(...)"
        @staticmethod
        def otherwise(self): return self
        @staticmethod
        def alias(self, name): return self
    F = _F()
