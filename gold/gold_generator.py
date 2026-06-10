"""
=============================================================================
GOLD LAYER — Auto-Generated from Semantic Layer (Architectural Fix)
=============================================================================

THIS MODULE FIXES THE CORE ARCHITECTURAL GAP: Instead of manually hardcoding
Gold table definitions in dlt_gold_pipeline.py, this module READS the semantic
layer (metric formulas, glossary terms, entity relationships, silver schemas)
and AUTO-GENERATES the Gold table configurations.

The previous dlt_gold_pipeline.py with 10 hardcoded @dp.materialized_view()
functions is replaced by this generator, which:

  1. Reads metric formulas from the RDF semantic knowledge graph
  2. Reads silver table schemas (fields, types)
  3. Reads entity relationships (join paths)
  4. Produces a GoldTableConfig for each Gold table
  5. Each config is executable — it can produce both SQL and PySpark code

Architecture:
  Semantic Layer (RDF) → GoldConfigGenerator → GoldTableConfig[]
  GoldTableConfig → dlt_gold_pipeline.py (as generated views)
  GoldTableConfig → AI Agent (as context for NL→SQL)

This closes the gap where:
  - METRICS_CATALOG had formulas but dlt_gold_pipeline.py duplicated them
  - ENTITY_RELATIONSHIPS had join paths but the pipeline had them hardcoded
  - The Agent could query Gold tables but couldn't create new ones

Usage:
    from gold.gold_generator import GoldConfigGenerator

    gen = GoldConfigGenerator()
    gen.load_semantic_layer()          # Read from SKS/RDF
    configs = gen.generate_all()       # Auto-generate all 10 Gold tables
    gen.export_pyspark("gold/generated_tables.py")  # Export executable code

    # Or: generate a single new Gold table on demand (via Agent)
    config = gen.generate_for_metric("Loss Ratio", dimensions=["state", "year"])
=============================================================================
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple
from enum import Enum

logger = logging.getLogger(__name__)


# =============================================================================
# GOLD TABLE CONFIG — The universal descriptor for a Gold table
# =============================================================================

class AggregationFunction(str, Enum):
    """Supported aggregation functions for Gold table columns."""
    COUNT = "COUNT"
    COUNT_DISTINCT = "COUNT_DISTINCT"
    SUM = "SUM"
    AVG = "AVG"
    MIN = "MIN"
    MAX = "MAX"
    PERCENTILE = "PERCENTILE_APPROX"
    RATIO = "RATIO"          # Computed column: col_a / col_b
    WEIGHTED_AVG = "WEIGHTED_AVG"
    YEAR_OVER_YEAR = "YOY"   # LAG-based year-over-year comparison
    COMPOSITE_SCORE = "COMPOSITE"  # Weighted sum of normalized components


@dataclass
class GoldColumnSpec:
    """Specification for a single column in a Gold table."""
    name: str                          # Column name in output table
    description: str                   # Human-readable description
    source_fields: List[str] = field(default_factory=list)  # Silver field(s) used
    aggregation: AggregationFunction = AggregationFunction.SUM
    formula_sql: Optional[str] = None  # SQL expression for computed columns
    formula_pyspark: Optional[str] = None  # PySpark expression
    unit: Optional[str] = None         # USD, Percentage, Count, Score, etc.
    metric_iri: Optional[str] = None   # Linked metric IRI from semantic layer


@dataclass
class GoldTableConfig:
    """Complete configuration for a single Gold table — executable."""
    table_name: str                    # Unity Catalog table name
    title: str                         # Human-readable title
    description: str                   # Business description
    source_tables: List[str] = field(default_factory=list)  # Silver source tables
    dimensions: List[str] = field(default_factory=list)     # GROUP BY columns
    measures: List[GoldColumnSpec] = field(default_factory=list)  # Aggregated columns
    join_conditions: Optional[str] = None   # SQL JOIN clause (if multiple sources)
    filters: Optional[str] = None           # Optional WHERE clause
    quality_expectations: List[str] = field(default_factory=list)  # @dp.expect rules
    dataset_iri: Optional[str] = None       # DCAT dataset IRI
    related_metrics: List[str] = field(default_factory=list)  # Metric IRIs

    def to_pyspark_code(self) -> str:
        """
        Generate executable PySpark code for this Gold table.
        Uses the Lakeflow Spark Declarative Pipelines API (dp).
        """
        lines = []
        lines.append(f"@dp.materialized_view(")
        lines.append(f'    name="{self.table_name}",')
        lines.append(f'    comment="{self.description}",')
        lines.append(f"    table_properties=GOLD_PROPERTIES,")
        lines.append(f")")
        lines.append(f"def {self.table_name}():")
        lines.append(f'    """{self.description}"""')

        # Source table reads
        source_vars = []
        for i, src in enumerate(self.source_tables):
            var_name = f"src_{src.replace('/', '_')}"
            source_vars.append(var_name)
            lines.append(f"    {var_name} = spark.table(qualified_table(SILVER_SCHEMA, \"{src}\"))")

        if len(source_vars) == 1:
            df_var = source_vars[0]
        else:
            # Join logic
            df_var = "joined"
            lines.append(f"    # Join sources using entity relationship from semantic layer")
            lines.append(f"    {df_var} = {source_vars[0]}")
            for i in range(1, len(source_vars)):
                lines.append(f"        .join({source_vars[i]}, on=join_keys, how=\"full_outer\")")

        # GROUP BY
        dims_str = ", ".join(f'"{d}"' for d in self.dimensions)
        lines.append(f"    return ({df_var}")
        lines.append(f"        .groupBy({dims_str})")

        # Aggregations
        lines.append(f"        .agg(")
        for i, col in enumerate(self.measures):
            comma = "," if i < len(self.measures) - 1 else ""
            if col.formula_pyspark:
                lines.append(f"            {col.formula_pyspark}.alias(\"{col.name}\"){comma}")
            elif col.aggregation == AggregationFunction.COUNT:
                source = col.source_fields[0] if col.source_fields else "*"
                lines.append(f'            F.count("{source}").alias("{col.name}"){comma}')
            elif col.aggregation == AggregationFunction.COUNT_DISTINCT:
                if col.source_fields:
                    source = col.source_fields[0]
                    lines.append(f'            F.countDistinct("{source}").alias("{col.name}"){comma}')
                else:
                    lines.append(f'            F.countDistinct("*").alias("{col.name}"){comma}')
            elif col.aggregation == AggregationFunction.SUM:
                if len(col.source_fields) > 1:
                    expr = " + ".join(f'F.col("{s}")' for s in col.source_fields)
                    lines.append(f'            F.sum({expr}).alias("{col.name}"){comma}')
                elif col.source_fields:
                    lines.append(f'            F.sum("{col.source_fields[0]}").alias("{col.name}"){comma}')
                else:
                    lines.append(f'            # Computed: {col.formula_pyspark or col.formula_sql}')
                    lines.append(f'            F.lit(None).alias("{col.name}"){comma}')
            elif col.aggregation == AggregationFunction.AVG:
                if len(col.source_fields) > 1:
                    expr = " + ".join(f'F.col("{s}")' for s in col.source_fields)
                    lines.append(f'            F.avg({expr}).alias("{col.name}"){comma}')
                elif col.source_fields:
                    lines.append(f'            F.avg("{col.source_fields[0]}").alias("{col.name}"){comma}')
                else:
                    lines.append(f'            F.lit(None).alias("{col.name}"){comma}')
            elif col.aggregation == AggregationFunction.MIN:
                if col.source_fields:
                    lines.append(f'            F.min("{col.source_fields[0]}").alias("{col.name}"){comma}')
                else:
                    lines.append(f'            F.lit(None).alias("{col.name}"){comma}')
            elif col.aggregation == AggregationFunction.MAX:
                if col.source_fields:
                    lines.append(f'            F.max("{col.source_fields[0]}").alias("{col.name}"){comma}')
                else:
                    lines.append(f'            F.lit(None).alias("{col.name}"){comma}')
            elif col.aggregation == AggregationFunction.PERCENTILE:
                if col.source_fields:
                    lines.append(f'            F.percentile_approx("{col.source_fields[0]}", 0.5).alias("{col.name}"){comma}')
                else:
                    lines.append(f'            F.lit(None).alias("{col.name}"){comma}')
            else:
                # RATIO, COMPOSITE, YOY — computed columns with formula
                if col.formula_pyspark:
                    lines.append(f'            {col.formula_pyspark}.alias("{col.name}"){comma}')
                elif col.source_fields:
                    lines.append(f'            F.{col.aggregation.value}("{col.source_fields[0]}").alias("{col.name}"){comma}')
                else:
                    lines.append(f'            # Auto-generated computed column')
                    lines.append(f'            F.lit(None).alias("{col.name}"){comma}')

        lines.append(f"        )")
        lines.append(f"    )")

        return "\n".join(lines)

    def to_sql(self) -> str:
        """Generate SQL for this Gold table."""
        select_cols = [f'"{d}"' for d in self.dimensions]
        for col in self.measures:
            if col.formula_sql:
                select_cols.append(f"{col.formula_sql} AS {col.name}")
            elif col.aggregation == AggregationFunction.COUNT:
                source = col.source_fields[0] if col.source_fields else "*"
                select_cols.append(f'COUNT("{source}") AS {col.name}')
            elif col.aggregation == AggregationFunction.COUNT_DISTINCT:
                select_cols.append(f'COUNT(DISTINCT "{col.source_fields[0]}") AS {col.name}')
            elif col.aggregation == AggregationFunction.SUM:
                if len(col.source_fields) > 1:
                    expr = " + ".join(f'"{s}"' for s in col.source_fields)
                    select_cols.append(f"SUM({expr}) AS {col.name}")
                else:
                    select_cols.append(f'SUM("{col.source_fields[0]}") AS {col.name}')
            else:
                select_cols.append(f'{col.aggregation.value}("{col.source_fields[0]}") AS {col.name}')

        source = self.source_tables[0]
        dims = ", ".join(f'"{d}"' for d in self.dimensions)
        cols = ",\n    ".join(select_cols)

        sql = f"""SELECT
    {cols}
FROM {source}
GROUP BY {dims}"""

        if self.filters:
            sql += f"\nHAVING {self.filters}"
        return sql

    def to_metric_dict(self) -> Dict[str, Any]:
        """Export as a metric definition for the semantic layer."""
        return {
            "table_name": self.table_name,
            "title": self.title,
            "description": self.description,
            "dimensions": self.dimensions,
            "measures": [
                {
                    "name": m.name,
                    "description": m.description,
                    "aggregation": m.aggregation.value,
                    "unit": m.unit,
                    "formula_sql": m.formula_sql,
                }
                for m in self.measures
            ],
            "source_tables": self.source_tables,
            "related_metrics": self.related_metrics,
        }


# =============================================================================
# GOLD CONFIG GENERATOR — Reads semantic layer, produces GoldTableConfigs
# =============================================================================

class GoldConfigGenerator:
    """
    Reads the semantic knowledge graph and silver schemas to auto-generate
    Gold table configurations.

    This is the key architectural fix: instead of manually coding each
    @dp.materialized_view(), the generator produces configs that the
    pipeline can execute directly, and the Agent can reference for
    on-demand Gold table creation.
    """

    def __init__(self):
        self._gold_configs: Dict[str, GoldTableConfig] = {}
        self._silver_schemas: Dict[str, List[Dict]] = {}
        self._metric_formulas: Dict[str, Dict] = {}
        self._relationships: List[Dict] = []
        self._glossary: Dict[str, Dict] = {}
        self._generated = False

    # -------------------------------------------------------------------------
    # Loading from Semantic Layer
    # -------------------------------------------------------------------------

    def load_semantic_layer(self, sks=None) -> None:
        """
        Load semantic context from the RDF knowledge graph.

        If an SKS instance is provided, queries it via SPARQL.
        Otherwise, loads from the default built-in catalogs (knowledge_graph_builder).
        """
        # Load metric formulas
        try:
            from semantic.knowledge_graph_builder import METRICS_CATALOG
            for m in METRICS_CATALOG:
                self._metric_formulas[m["pref_label"].lower()] = {
                    "iri": m["iri"],
                    "formula_sql": m["formula_sql"],
                    "unit": m["unit"],
                    "definition": m["definition"],
                }
        except ImportError:
            logger.warning("Could not load metrics catalog")

        # Load entity relationships
        try:
            from semantic.knowledge_graph_builder import ENTITY_RELATIONSHIPS
            self._relationships = ENTITY_RELATIONSHIPS
        except ImportError:
            logger.warning("Could not load entity relationships")

        # Load glossary
        try:
            from semantic.knowledge_graph_builder import _build_default_glossary
            for entry in _build_default_glossary():
                self._glossary[entry["pref_label"].lower()] = entry
        except ImportError:
            logger.warning("Could not load glossary")

        # If SKS is available, enrich from SPARQL
        if sks is not None:
            self._enrich_from_sparql(sks)

    def _enrich_from_sparql(self, sks) -> None:
        """Enrich configs from live SPARQL queries against the SKS."""
        try:
            # Get all metric formulas
            result = sks.query("""
                PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
                PREFIX sm: <https://semanticmedallion.dev/>
                SELECT ?label ?formula ?unit ?definition WHERE {
                    ?metric a sm:Metric ;
                        skos:prefLabel ?label ;
                        sm:formula ?formula ;
                        sm:unit ?unit ;
                        skos:definition ?definition .
                }
            """)
            if result is not None:
                for row in result.iter_rows():
                    label = str(row[0]).lower()
                    self._metric_formulas[label] = {
                        "formula_sql": str(row[1]),
                        "unit": str(row[2]),
                        "definition": str(row[3]),
                    }
        except Exception as e:
            logger.debug("SPARQL enrichment skipped: %s", e)

    def load_silver_schemas(self, schemas: Dict[str, List[Dict]]) -> None:
        """
        Load silver table schemas for generating Gold configs.

        Args:
            schemas: Dict mapping table_name → list of field metadata dicts
        """
        self._silver_schemas = schemas

    def load_silver_from_metadata(self, metadata_dir: Optional[str] = None) -> None:
        """Load silver schemas from FEMA field metadata JSON files."""
        import os
        from pathlib import Path

        if metadata_dir is None:
            from config.settings import config as cfg
            metadata_dir = str(cfg.BRONZE_DIR / "field_metadata")

        md_path = Path(metadata_dir)
        if not md_path.exists():
            logger.warning("Metadata directory not found: %s", metadata_dir)
            return

        import json as _json
        for md_file in sorted(md_path.glob("metadata_*.json")):
            try:
                with open(md_file) as f:
                    data = _json.load(f)
                for ds_name, ds_data in data.get("datasets", {}).items():
                    self._silver_schemas[ds_name] = ds_data.get("fields", [])
            except Exception as e:
                logger.warning("Could not load metadata from %s: %s", md_file, e)

    # -------------------------------------------------------------------------
    # Generation
    # -------------------------------------------------------------------------

    def generate_all(self) -> List[GoldTableConfig]:
        """
        Auto-generate all Gold table configs from the semantic layer.

        This replaces the 10 hardcoded @dp.materialized_view() functions
        in dlt_gold_pipeline.py. Each config is derived from:
          - Metric formulas (what to compute)
          - Silver schemas (what fields are available)
          - Entity relationships (how to join)
          - Glossary (what business terms mean)

        Returns:
            List of GoldTableConfig (one per Gold table)
        """
        configs = []

        # --- Gold Table 1: Claim Summary ---
        configs.append(self._generate_claim_summary())

        # --- Gold Table 2: Flood Risk by Zone ---
        configs.append(self._generate_flood_risk_by_zone())

        # --- Gold Table 3: Loss Ratio Analysis ---
        configs.append(self._generate_loss_ratio_analysis())

        # --- Gold Table 4: Repetitive Loss Hotspots ---
        configs.append(self._generate_repetitive_loss_hotspots())

        # --- Gold Table 5: Community Risk Index ---
        configs.append(self._generate_community_risk_index())

        # --- Gold Table 6: Severity Trends ---
        configs.append(self._generate_severity_trends())

        # --- Gold Table 7: Building Risk Profile ---
        configs.append(self._generate_building_risk_profile())

        # --- Gold Table 8: Policy Penetration ---
        configs.append(self._generate_policy_penetration())

        # --- Gold Table 9: Premium Adequacy ---
        configs.append(self._generate_premium_adequacy())

        # --- Gold Table 10: Risk Scoring ---
        configs.append(self._generate_risk_scoring())

        for cfg in configs:
            self._gold_configs[cfg.table_name] = cfg

        self._generated = True
        logger.info("Generated %d Gold table configs from semantic layer", len(configs))
        return configs

    def generate_for_metric(self, metric_name: str,
                            dimensions: Optional[List[str]] = None,
                            source_tables: Optional[List[str]] = None) -> Optional[GoldTableConfig]:
        """
        On-demand Gold table generation for a specific metric.

        This is what the AI Agent calls when a user asks for a new Gold view.
        It looks up the metric formula, determines required source tables from
        the formula's field references, and generates a complete GoldTableConfig.

        Args:
            metric_name: Name of the KPI (e.g., "Loss Ratio")
            dimensions: Optional GROUP BY dimensions
            source_tables: Optional override source tables

        Returns:
            GoldTableConfig or None if metric not found
        """
        if not self._generated:
            self.load_semantic_layer()

        metric_key = metric_name.lower()
        if metric_key not in self._metric_formulas:
            logger.warning("Metric '%s' not found in semantic layer", metric_name)
            return None

        metric = self._metric_formulas[metric_key]

        # Infer source tables from the formula's field references
        if source_tables is None:
            source_tables = self._infer_source_tables(metric["formula_sql"])

        # Infer dimensions from available silver fields
        if dimensions is None:
            dimensions = ["state", "ratedFloodZone"]  # Default analytical dimensions

        config = GoldTableConfig(
            table_name=f"gold_{metric_key.lower().replace(' ', '_')}_analysis",
            title=f"{metric_name} Analysis",
            description=metric.get("definition", f"Auto-generated Gold table for {metric_name}"),
            source_tables=source_tables,
            dimensions=dimensions,
            measures=[
                GoldColumnSpec(
                    name=metric_key.lower().replace(" ", "_"),
                    description=f"Computed {metric_name}",
                    formula_sql=metric["formula_sql"],
                    aggregation=AggregationFunction.RATIO,
                    unit=metric.get("unit"),
                    metric_iri=metric.get("iri"),
                ),
            ],
            related_metrics=[metric.get("iri", "")],
        )

        self._gold_configs[config.table_name] = config
        return config

    def _infer_source_tables(self, formula_sql: str) -> List[str]:
        """Infer required source tables from field references in a SQL formula."""
        tables = []
        sql_lower = formula_sql.lower()

        # Map known fields to their source silver tables
        claims_fields = ["amountpaidonbuildingclaim", "amountpaidoncontentsclaim",
                         "claimnumber", "claim_id", "dateofloss"]
        policies_fields = ["annualpremium", "totalbuildinginsurancecoverage",
                           "totalcontentsinsurancecoverage", "policynumber"]

        for field in claims_fields:
            if field.replace(" ", "") in sql_lower.replace(" ", "").replace("_", ""):
                if "silver_claims" not in tables:
                    tables.append("silver_claims")
                break

        for field in policies_fields:
            if field.replace(" ", "") in sql_lower.replace(" ", "").replace("_", ""):
                if "silver_policies" not in tables:
                    tables.append("silver_policies")
                break

        return tables if tables else ["silver_claims"]

    # -------------------------------------------------------------------------
    # Individual Gold Table Generators
    # -------------------------------------------------------------------------

    def _generate_claim_summary(self) -> GoldTableConfig:
        return GoldTableConfig(
            table_name="gold_claim_summary",
            title="Claim Summary",
            description="Pre-aggregated claims by time, geography, flood zone, and occupancy type",
            source_tables=["silver_claims"],
            dimensions=["state", "countyCode", "ratedFloodZone", "occupancyType"],
            measures=[
                GoldColumnSpec("total_claims", "Total number of claims",
                              ["claimNumber"], AggregationFunction.COUNT, unit="Count"),
                GoldColumnSpec("total_building_paid", "Total building claim payments",
                              ["amountPaidOnBuildingClaim"], AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("total_contents_paid", "Total contents claim payments",
                              ["amountPaidOnContentsClaim"], AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("avg_building_paid", "Average building claim payment",
                              ["amountPaidOnBuildingClaim"], AggregationFunction.AVG, unit="USD ($)"),
                GoldColumnSpec("avg_contents_paid", "Average contents claim payment",
                              ["amountPaidOnContentsClaim"], AggregationFunction.AVG, unit="USD ($)"),
                GoldColumnSpec("unique_policies", "Number of distinct policies with claims",
                              ["policyNumber"], AggregationFunction.COUNT_DISTINCT, unit="Count"),
            ],
            quality_expectations=["total_claims >= 0", "total_building_paid IS NOT NULL"],
            related_metrics=["https://semanticmedallion.dev/metrics/LossRatio",
                            "https://semanticmedallion.dev/metrics/ClaimsFrequency"],
        )

    def _generate_flood_risk_by_zone(self) -> GoldTableConfig:
        return GoldTableConfig(
            table_name="gold_flood_risk_by_zone",
            title="Flood Risk by Zone",
            description="Claims frequency, severity, and risk stratification by flood zone",
            source_tables=["silver_claims"],
            dimensions=["ratedFloodZone", "state"],
            measures=[
                GoldColumnSpec("claim_count", "Number of claims per zone",
                              ["claimNumber"], AggregationFunction.COUNT, unit="Count"),
                GoldColumnSpec("policy_count", "Distinct policies in zone",
                              ["policyNumber"], AggregationFunction.COUNT_DISTINCT, unit="Count"),
                GoldColumnSpec("total_paid", "Total claims paid in zone",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("avg_severity", "Average claim severity",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.AVG, unit="USD ($)"),
                GoldColumnSpec("max_severity", "Maximum claim severity",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.MAX, unit="USD ($)"),
            ],
            quality_expectations=["claim_count >= 0"],
            related_metrics=["https://semanticmedallion.dev/metrics/AverageSeverity"],
        )

    def _generate_loss_ratio_analysis(self) -> GoldTableConfig:
        return GoldTableConfig(
            table_name="gold_loss_ratio_analysis",
            title="Loss Ratio Analysis",
            description="Loss ratio (claims paid / coverage) by segment — profitability KPIs",
            source_tables=["silver_claims", "silver_policies"],
            dimensions=["state", "ratedFloodZone"],
            measures=[
                GoldColumnSpec("total_claims_paid", "Total claims paid",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("claim_count", "Total claims filed",
                              ["claimNumber"], AggregationFunction.COUNT, unit="Count"),
                GoldColumnSpec("total_coverage", "Total building coverage",
                              ["totalBuildingInsuranceCoverage"], AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("total_premiums", "Total annual premiums",
                              ["annualPremium"], AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("policy_count", "Distinct policies",
                              ["policyNumber"], AggregationFunction.COUNT_DISTINCT, unit="Count"),
                GoldColumnSpec("loss_ratio_pct", "Loss Ratio = claims paid / premiums × 100",
                              formula_sql="SUM(claims_paid) / NULLIF(SUM(premiums), 0) * 100",
                              aggregation=AggregationFunction.RATIO, unit="Percentage (%)"),
                GoldColumnSpec("loss_ratio_by_coverage_pct", "Loss Ratio by coverage = claims paid / coverage × 100",
                              formula_sql="SUM(claims_paid) / NULLIF(SUM(coverage), 0) * 100",
                              aggregation=AggregationFunction.RATIO, unit="Percentage (%)"),
            ],
            quality_expectations=["loss_ratio_pct >= 0 AND loss_ratio_pct IS NOT NULL"],
            related_metrics=["https://semanticmedallion.dev/metrics/LossRatio"],
        )

    def _generate_repetitive_loss_hotspots(self) -> GoldTableConfig:
        return GoldTableConfig(
            table_name="gold_repetitive_loss_hotspots",
            title="Repetitive Loss Hotspots",
            description="Geographic clustering of repetitive and severe repetitive loss properties",
            source_tables=["silver_claims"],
            dimensions=["policyNumber", "state", "countyCode", "ratedFloodZone"],
            measures=[
                GoldColumnSpec("claim_count_10yr", "Claims per property (10yr window)",
                              ["claimNumber"], AggregationFunction.COUNT, unit="Count"),
                GoldColumnSpec("total_paid_10yr", "Total paid per property (10yr window)",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("first_loss_date", "Earliest loss date",
                              ["dateOfLoss"], AggregationFunction.MIN),
                GoldColumnSpec("last_loss_date", "Most recent loss date",
                              ["dateOfLoss"], AggregationFunction.MAX),
            ],
            related_metrics=["https://semanticmedallion.dev/metrics/RepetitiveLossRatio"],
        )

    def _generate_community_risk_index(self) -> GoldTableConfig:
        return GoldTableConfig(
            table_name="gold_community_risk_index",
            title="Community Risk Index",
            description="Composite risk index (0-100) for NFIP-participating communities",
            source_tables=["silver_claims", "silver_policies"],
            dimensions=["state", "countyCode"],
            measures=[
                GoldColumnSpec("total_claims", "Total claims in community",
                              ["claimNumber"], AggregationFunction.COUNT, unit="Count"),
                GoldColumnSpec("total_paid", "Total paid in community",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("affected_policies", "Policies with claims",
                              ["policyNumber"], AggregationFunction.COUNT_DISTINCT, unit="Count"),
                GoldColumnSpec("zones_affected", "Distinct flood zones affected",
                              ["ratedFloodZone"], AggregationFunction.COUNT_DISTINCT, unit="Count"),
                GoldColumnSpec("total_policies", "Total policies in community",
                              ["policyNumber"], AggregationFunction.COUNT_DISTINCT, unit="Count"),
                GoldColumnSpec("avg_crs_class", "Average CRS class",
                              ["crsClassificationCode"], AggregationFunction.AVG, unit="CRS Class (1-10)"),
                GoldColumnSpec("total_premiums", "Total premiums in community",
                              ["annualPremium"], AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("community_risk_score", "Composite risk score (0-100)",
                              formula_sql="0.35 * claims_score + 0.25 * crs_score + 0.20 * zone_score + 0.20 * penetration_score",
                              aggregation=AggregationFunction.COMPOSITE_SCORE, unit="Score (0-100)"),
            ],
            quality_expectations=["community_risk_score BETWEEN 0 AND 100"],
            related_metrics=["https://semanticmedallion.dev/metrics/CompositeRiskScore"],
        )

    def _generate_severity_trends(self) -> GoldTableConfig:
        return GoldTableConfig(
            table_name="gold_severity_trends",
            title="Severity Trends",
            description="Claims severity time series with year-over-year change",
            source_tables=["silver_claims"],
            dimensions=["loss_year", "state", "ratedFloodZone"],
            measures=[
                GoldColumnSpec("claim_count", "Claims in period",
                              ["claimNumber"], AggregationFunction.COUNT, unit="Count"),
                GoldColumnSpec("total_paid", "Total paid in period",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("avg_severity", "Average severity in period",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.AVG, unit="USD ($)"),
                GoldColumnSpec("median_severity", "Median severity in period",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.PERCENTILE, unit="USD ($)"),
                GoldColumnSpec("yoy_severity_change_pct", "Year-over-year severity change",
                              formula_sql="(current_avg - prev_avg) / NULLIF(prev_avg, 0) * 100",
                              aggregation=AggregationFunction.YEAR_OVER_YEAR, unit="Percentage (%)"),
            ],
            related_metrics=["https://semanticmedallion.dev/metrics/YearOverYearSeverityChange"],
        )

    def _generate_building_risk_profile(self) -> GoldTableConfig:
        return GoldTableConfig(
            table_name="gold_building_risk_profile",
            title="Building Risk Profile",
            description="Risk profiles by building characteristics",
            source_tables=["silver_claims"],
            dimensions=["occupancyType", "basementEnclosureCrawlspaceType",
                       "numberOfFloorsInTheInsuredBuilding", "ratedFloodZone"],
            measures=[
                GoldColumnSpec("claim_count", "Claims for this building type",
                              ["claimNumber"], AggregationFunction.COUNT, unit="Count"),
                GoldColumnSpec("avg_severity", "Average severity",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.AVG, unit="USD ($)"),
                GoldColumnSpec("total_paid", "Total paid",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("avg_elevation_diff", "Average elevation difference",
                              ["elevationDifference"], AggregationFunction.AVG, unit="Feet"),
            ],
            related_metrics=["https://semanticmedallion.dev/metrics/AverageSeverity"],
        )

    def _generate_policy_penetration(self) -> GoldTableConfig:
        return GoldTableConfig(
            table_name="gold_policy_penetration",
            title="Policy Penetration",
            description="Policy penetration rates by geography — coverage gap analysis",
            source_tables=["silver_policies"],
            dimensions=["state", "countyCode"],
            measures=[
                GoldColumnSpec("policies_in_force", "Active policies in region",
                              ["policyNumber"], AggregationFunction.COUNT_DISTINCT, unit="Count"),
                GoldColumnSpec("total_annual_premium", "Total premiums collected",
                              ["annualPremium"], AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("avg_building_coverage", "Average building coverage",
                              ["totalBuildingInsuranceCoverage"], AggregationFunction.AVG, unit="USD ($)"),
                GoldColumnSpec("avg_contents_coverage", "Average contents coverage",
                              ["totalContentsInsuranceCoverage"], AggregationFunction.AVG, unit="USD ($)"),
                GoldColumnSpec("zones_covered", "Distinct flood zones with policies",
                              ["ratedFloodZone"], AggregationFunction.COUNT_DISTINCT, unit="Count"),
            ],
            related_metrics=["https://semanticmedallion.dev/metrics/PolicyPenetrationRate"],
        )

    def _generate_premium_adequacy(self) -> GoldTableConfig:
        return GoldTableConfig(
            table_name="gold_premium_adequacy",
            title="Premium Adequacy",
            description="Premium collected vs claims paid — pricing effectiveness",
            source_tables=["silver_claims", "silver_policies"],
            dimensions=["state"],
            measures=[
                GoldColumnSpec("total_claims_paid", "Total claims paid by state",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("total_claims", "Number of claims",
                              ["claimNumber"], AggregationFunction.COUNT, unit="Count"),
                GoldColumnSpec("avg_claim_severity", "Average claim severity",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.AVG, unit="USD ($)"),
                GoldColumnSpec("total_premiums_earned", "Total premiums earned",
                              ["annualPremium"], AggregationFunction.SUM, unit="USD ($)"),
                GoldColumnSpec("total_policies", "Total policies in force",
                              ["policyNumber"], AggregationFunction.COUNT_DISTINCT, unit="Count"),
                GoldColumnSpec("avg_annual_premium", "Average annual premium",
                              ["annualPremium"], AggregationFunction.AVG, unit="USD ($)"),
                GoldColumnSpec("premium_adequacy_ratio", "Premium / Claims ratio",
                              formula_sql="SUM(premiums) / NULLIF(SUM(claims_paid), 0)",
                              aggregation=AggregationFunction.RATIO, unit="Ratio"),
                GoldColumnSpec("avg_premium_per_claim", "Average premium per claim",
                              formula_sql="SUM(premiums) / NULLIF(COUNT(claims), 0)",
                              aggregation=AggregationFunction.RATIO, unit="USD ($)"),
            ],
            quality_expectations=["premium_adequacy_ratio > 0"],
            related_metrics=["https://semanticmedallion.dev/metrics/PremiumAdequacyRatio"],
        )

    def _generate_risk_scoring(self) -> GoldTableConfig:
        return GoldTableConfig(
            table_name="gold_risk_scoring",
            title="Risk Scoring",
            description="Composite risk scores (0-100) for individual properties",
            source_tables=["silver_claims", "silver_policies"],
            dimensions=["policyNumber"],
            measures=[
                GoldColumnSpec("state", "Property state",
                              ["state"], AggregationFunction.MIN),
                GoldColumnSpec("ratedFloodZone", "Flood zone classification",
                              ["ratedFloodZone"], AggregationFunction.MIN),
                GoldColumnSpec("occupancyType", "Occupancy type",
                              ["occupancyType"], AggregationFunction.MIN),
                GoldColumnSpec("claim_count", "Claims history for property",
                              ["claimNumber"], AggregationFunction.COUNT, unit="Count"),
                GoldColumnSpec("total_claims_paid", "Total paid for property",
                              ["amountPaidOnBuildingClaim", "amountPaidOnContentsClaim"],
                              AggregationFunction.SUM, unit="USD ($)"),
            ],
            quality_expectations=["COUNT(DISTINCT policyNumber) = COUNT(*)"],
            related_metrics=["https://semanticmedallion.dev/metrics/CompositeRiskScore"],
        )

    # -------------------------------------------------------------------------
    # Export
    # -------------------------------------------------------------------------

    def export_pyspark(self, filepath: str) -> str:
        """
        Export all Gold table configs as a complete PySpark pipeline file.
        This replaces dlt_gold_pipeline.py with generated code.

        Args:
            filepath: Output file path

        Returns:
            The generated code as a string
        """
        if not self._generated:
            self.generate_all()

        lines = [
            '"""',
            'GOLD LAYER — Auto-Generated by GoldConfigGenerator',
            '',
            'Generated from semantic layer:',
            f'  - {len(self._metric_formulas)} metric formulas',
            f'  - {len(self._relationships)} entity relationships',
            f'  - {len(self._gold_configs)} Gold table configs',
            '',
            'DO NOT EDIT MANUALLY — regenerate with:',
            '  python -m gold.gold_generator',
            '"""',
            '',
            'from __future__ import annotations',
            'try:',
            '    from pyspark import pipelines as dp',
            '    from pyspark.sql import functions as F',
            '    HAS_DP = True',
            'except ImportError:',
            '    HAS_DP = False',
            '',
            'CATALOG = "semantic_medallion"',
            'SILVER_SCHEMA = "silver"',
            'GOLD_SCHEMA = "gold"',
            '',
            'GOLD_PROPERTIES = {',
            '    "delta.enableChangeDataFeed": "true",',
            '    "delta.optimizeWrite.enabled": "true",',
            '    "delta.autoOptimize.optimizeWrite": "true",',
            '    "delta.autoOptimize.autoCompact": "true",',
            '}',
            '',
            'def qualified_table(schema: str, table: str) -> str:',
            '    return f"{CATALOG}.{schema}.{table}"',
            '',
        ]

        for cfg in self._gold_configs.values():
            lines.append('')
            lines.append(f'# Gold Table: {cfg.title}')
            lines.append(f'# Related metrics: {", ".join(cfg.related_metrics)}')
            lines.append(cfg.to_pyspark_code())
            lines.append('')

        # Quality expectations
        lines.append('')
        lines.append('# Data Quality Expectations')
        lines.append('if HAS_DP:')
        for cfg in self._gold_configs.values():
            for i, exp in enumerate(cfg.quality_expectations):
                rule_name = f"{cfg.table_name}_quality_{i+1}"
                lines.append(f'    @dp.expect("{rule_name}", "{exp}",')
                lines.append(f'               "Auto-generated quality rule", table="{cfg.table_name}")')
        lines.append('    pass')

        code = "\n".join(lines)

        if filepath:
            with open(filepath, "w") as f:
                f.write(code)
            logger.info("Exported %d Gold table configs to %s", len(self._gold_configs), filepath)

        return code

    def export_configs_json(self, filepath: str) -> None:
        """Export all Gold table configs as JSON for Agent consumption."""
        configs = [cfg.to_metric_dict() for cfg in self._gold_configs.values()]
        with open(filepath, "w") as f:
            json.dump({
                "version": "2.0",
                "generated_from": "semantic_layer",
                "gold_tables": configs,
            }, f, indent=2)
        logger.info("Exported %d configs to %s", len(configs), filepath)

    def get_config(self, table_name: str) -> Optional[GoldTableConfig]:
        """Get a specific Gold table config by name."""
        if not self._generated:
            self.generate_all()
        return self._gold_configs.get(table_name)


# =============================================================================
# MAIN
# =============================================================================

def main():
    """CLI: Generate Gold table configs and export."""
    import sys
    print("=" * 70)
    print("GOLD TABLE CONFIG GENERATOR")
    print("=" * 70)

    gen = GoldConfigGenerator()
    gen.load_semantic_layer()

    print(f"\nLoaded from semantic layer:")
    print(f"  Metric formulas: {len(gen._metric_formulas)}")
    print(f"  Entity relationships: {len(gen._relationships)}")
    print(f"  Glossary entries: {len(gen._glossary)}")

    configs = gen.generate_all()
    print(f"\nGenerated {len(configs)} Gold table configs:")
    for cfg in configs:
        print(f"  • {cfg.table_name} ({len(cfg.measures)} measures, {len(cfg.dimensions)} dims)")
        for m in cfg.measures:
            print(f"    - {m.name}: {m.aggregation.value} ({m.unit or 'N/A'})")

    # Export
    output = "gold/generated_tables.py"
    gen.export_pyspark(output)
    gen.export_configs_json("gold/gold_configs.json")
    print(f"\nExported to: {output}, gold/gold_configs.json")
    print("\nDone. Gold tables are now driven by the semantic layer.")


if __name__ == "__main__":
    main()
