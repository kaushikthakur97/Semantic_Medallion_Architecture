"""
=============================================================================
SEMANTIC KNOWLEDGE SPACE — Knowledge Graph Builder
=============================================================================

Builds the complete RDF knowledge graph using maplib from:
  1. SME-authored code mappings (config/code_mappings.py)
  2. Gold layer table schemas (Unity Catalog)
  3. Metric/KPI definitions
  4. Dataset catalog entries
  5. Entity relationship definitions

This replaces the hand-rolled semantic_web_catalog.py completely.
All RDF generation now uses maplib's OTTR template engine.

Architecture:
  Code Mappings → DataFrame → OTTR Template → maplib RDF Graph
  Gold Schemas  → DataFrame → OTTR Template → maplib RDF Graph
  Metric Defs   → DataFrame → OTTR Template → maplib RDF Graph

Usage:
    from semantic.knowledge_graph_builder import KnowledgeGraphBuilder
    from config.code_mappings import ALL_CODE_MAPPINGS

    builder = KnowledgeGraphBuilder()
    builder.build_from_code_mappings(ALL_CODE_MAPPINGS)
    builder.build_metrics_catalog()
    builder.build_dataset_catalog(gold_tables)
    builder.validate()

    # Export
    builder.sks.to_turtle("semantic_knowledge_graph.ttl")
    builder.sks.to_parquet("semantic_knowledge_graph.parquet")
=============================================================================
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import polars as pl

from semantic.maplib_engine import (
    NAMESPACES,
    SemanticKnowledgeSpace,
    create_glossary_template,
    create_metric_template,
    create_dataset_template,
    create_code_concept_template,
    create_relationship_template,
)
from semantic.iri_minting import IRIMinter, EntityType, NAMESPACES as IRI_NAMESPACES

logger = logging.getLogger(__name__)


# =============================================================================
# GOLD TABLE CATALOG — Descriptions for all 10 Gold tables
# =============================================================================

GOLD_TABLE_CATALOG: List[Dict[str, str]] = [
    {
        "iri": NAMESPACES["dataset"] + "gold_claim_summary",
        "title": "Claim Summary",
        "description": "Pre-aggregated claims by time period, geography, flood zone, and occupancy type. Supports loss ratio and severity analysis.",
        "table_name": "gold_claim_summary",
    },
    {
        "iri": NAMESPACES["dataset"] + "gold_flood_risk_by_zone",
        "title": "Flood Risk by Zone",
        "description": "Claims frequency, severity, and risk stratification metrics grouped by FEMA flood zone classification.",
        "table_name": "gold_flood_risk_by_zone",
    },
    {
        "iri": NAMESPACES["dataset"] + "gold_loss_ratio_analysis",
        "title": "Loss Ratio Analysis",
        "description": "Loss ratio (total claims paid / total premiums earned) segmented by state, zone, and occupancy — key profitability KPI.",
        "table_name": "gold_loss_ratio_analysis",
    },
    {
        "iri": NAMESPACES["dataset"] + "gold_repetitive_loss_hotspots",
        "title": "Repetitive Loss Hotspots",
        "description": "Geographic clustering of repetitive loss properties (RLP) and severe repetitive loss (SRL) properties for targeted mitigation.",
        "table_name": "gold_repetitive_loss_hotspots",
    },
    {
        "iri": NAMESPACES["dataset"] + "gold_community_risk_index",
        "title": "Community Risk Index",
        "description": "Composite risk index (0-100) for NFIP-participating communities combining flood zone exposure, claims history, and CRS rating.",
        "table_name": "gold_community_risk_index",
    },
    {
        "iri": NAMESPACES["dataset"] + "gold_severity_trends",
        "title": "Severity Trends",
        "description": "Claims severity time series with year-over-year change rates and moving averages for trend analysis.",
        "table_name": "gold_severity_trends",
    },
    {
        "iri": NAMESPACES["dataset"] + "gold_building_risk_profile",
        "title": "Building Risk Profile",
        "description": "Risk profiles segmented by building characteristics — occupancy type, basement configuration, number of floors, and obstruction type.",
        "table_name": "gold_building_risk_profile",
    },
    {
        "iri": NAMESPACES["dataset"] + "gold_policy_penetration",
        "title": "Policy Penetration",
        "description": "Policy penetration rates by geography with coverage gap analysis — identifies underserved communities.",
        "table_name": "gold_policy_penetration",
    },
    {
        "iri": NAMESPACES["dataset"] + "gold_premium_adequacy",
        "title": "Premium Adequacy",
        "description": "Premium collected vs claims paid ratio by segment — measures pricing effectiveness and actuarial soundness.",
        "table_name": "gold_premium_adequacy",
    },
    {
        "iri": NAMESPACES["dataset"] + "gold_risk_scoring",
        "title": "Risk Scoring",
        "description": "Composite risk scores (0-100) for individual properties based on flood zone, elevation, loss history, and community mitigation.",
        "table_name": "gold_risk_scoring",
    },
]


# =============================================================================
# METRIC / KPI CATALOG
# =============================================================================

METRICS_CATALOG: List[Dict[str, str]] = [
    {
        "iri": NAMESPACES["metric"] + "LossRatio",
        "pref_label": "Loss Ratio",
        "definition": "Ratio of total claims paid to total premiums earned over a period. A loss ratio > 100% indicates underwriting losses.",
        "formula_sql": "SUM(claims_paid) / NULLIF(SUM(premiums_earned), 0) * 100",
        "unit": "Percentage (%)",
    },
    {
        "iri": NAMESPACES["metric"] + "ClaimsFrequency",
        "pref_label": "Claims Frequency",
        "definition": "Number of claims filed per policy in force during a given period. Measures how often policyholders experience loss events.",
        "formula_sql": "COUNT(DISTINCT claim_id) / NULLIF(COUNT(DISTINCT policy_id), 0)",
        "unit": "Claims per Policy",
    },
    {
        "iri": NAMESPACES["metric"] + "AverageSeverity",
        "pref_label": "Average Severity",
        "definition": "Average dollar amount paid per claim. Higher severity indicates more damaging flood events on average.",
        "formula_sql": "AVG(amount_paid_on_building_claim + amount_paid_on_contents_claim)",
        "unit": "USD ($)",
    },
    {
        "iri": NAMESPACES["metric"] + "RepetitiveLossRatio",
        "pref_label": "Repetitive Loss Ratio",
        "definition": "Proportion of properties that have filed 2+ claims within a 10-year rolling window. Key indicator for mitigation prioritization.",
        "formula_sql": "COUNT(DISTINCT CASE WHEN claim_count >= 2 THEN property_id END) / NULLIF(COUNT(DISTINCT property_id), 0) * 100",
        "unit": "Percentage (%)",
    },
    {
        "iri": NAMESPACES["metric"] + "CompositeRiskScore",
        "pref_label": "Composite Risk Score",
        "definition": "0-100 composite score combining flood zone risk (40%), elevation (30%), loss history (20%), and community mitigation (10%).",
        "formula_sql": "0.40 * flood_zone_score + 0.30 * elevation_score + 0.20 * loss_history_score + 0.10 * community_mitigation_score",
        "unit": "Score (0-100)",
    },
    {
        "iri": NAMESPACES["metric"] + "PremiumAdequacyRatio",
        "pref_label": "Premium Adequacy Ratio",
        "definition": "Ratio of total premiums collected to total expected losses. Values > 1.0 indicate adequate pricing; < 1.0 suggests rate inadequacy.",
        "formula_sql": "SUM(annual_premium) / NULLIF(SUM(expected_annual_loss), 0)",
        "unit": "Ratio",
    },
    {
        "iri": NAMESPACES["metric"] + "PolicyPenetrationRate",
        "pref_label": "Policy Penetration Rate",
        "definition": "Percentage of eligible properties that carry NFIP flood insurance. Low penetration suggests coverage gaps and moral hazard.",
        "formula_sql": "COUNT(DISTINCT policy_id) / NULLIF(total_eligible_properties, 0) * 100",
        "unit": "Percentage (%)",
    },
    {
        "iri": NAMESPACES["metric"] + "ClaimDenialRate",
        "pref_label": "Claim Denial Rate",
        "definition": "Percentage of claims denied vs total claims filed. High denial rates may indicate coverage misunderstandings.",
        "formula_sql": "COUNT(CASE WHEN claim_status = 'DENIED' THEN 1 END) / NULLIF(COUNT(*), 0) * 100",
        "unit": "Percentage (%)",
    },
    {
        "iri": NAMESPACES["metric"] + "AverageClaimsProcessingDays",
        "pref_label": "Average Claims Processing Days",
        "definition": "Average number of days from date of loss to claim closure. Measures operational efficiency of claims handling.",
        "formula_sql": "AVG(DATEDIFF(claim_close_date, date_of_loss))",
        "unit": "Days",
    },
    {
        "iri": NAMESPACES["metric"] + "YearOverYearSeverityChange",
        "pref_label": "Year-over-Year Severity Change",
        "definition": "Percentage change in average claim severity compared to the same period in the prior year.",
        "formula_sql": "(AVG(severity_current_year) - AVG(severity_prior_year)) / NULLIF(AVG(severity_prior_year), 0) * 100",
        "unit": "Percentage (%)",
    },
]


# =============================================================================
# ENTITY RELATIONSHIPS (Join Paths)
# =============================================================================

ENTITY_RELATIONSHIPS: List[Dict[str, str]] = [
    {
        "iri": NAMESPACES["relationship"] + "ClaimsToPolicies",
        "source_entity": NAMESPACES["dataset"] + "gold_claim_summary",
        "target_entity": NAMESPACES["dataset"] + "gold_loss_ratio_analysis",
        "join_condition": "policy_id",
        "cardinality": "1:N",
    },
    {
        "iri": NAMESPACES["relationship"] + "PoliciesToPremiums",
        "source_entity": NAMESPACES["dataset"] + "gold_loss_ratio_analysis",
        "target_entity": NAMESPACES["dataset"] + "gold_premium_adequacy",
        "join_condition": "state, policy_year",
        "cardinality": "1:1",
    },
    {
        "iri": NAMESPACES["relationship"] + "PropertiesToRisk",
        "source_entity": NAMESPACES["dataset"] + "gold_flood_risk_by_zone",
        "target_entity": NAMESPACES["dataset"] + "gold_risk_scoring",
        "join_condition": "property_id",
        "cardinality": "1:1",
    },
    {
        "iri": NAMESPACES["relationship"] + "ClaimsToProperties",
        "source_entity": NAMESPACES["dataset"] + "gold_claim_summary",
        "target_entity": NAMESPACES["dataset"] + "gold_risk_scoring",
        "join_condition": "property_id",
        "cardinality": "N:1",
    },
    {
        "iri": NAMESPACES["relationship"] + "CommunityToRisk",
        "source_entity": NAMESPACES["dataset"] + "gold_community_risk_index",
        "target_entity": NAMESPACES["dataset"] + "gold_risk_scoring",
        "join_condition": "community_id",
        "cardinality": "1:N",
    },
    {
        "iri": NAMESPACES["relationship"] + "ClaimsToCommunities",
        "source_entity": NAMESPACES["dataset"] + "gold_repetitive_loss_hotspots",
        "target_entity": NAMESPACES["dataset"] + "gold_community_risk_index",
        "join_condition": "community_id",
        "cardinality": "N:1",
    },
    {
        "iri": NAMESPACES["relationship"] + "SeverityToRisk",
        "source_entity": NAMESPACES["dataset"] + "gold_severity_trends",
        "target_entity": NAMESPACES["dataset"] + "gold_flood_risk_by_zone",
        "join_condition": "flood_zone, year",
        "cardinality": "1:N",
    },
    {
        "iri": NAMESPACES["relationship"] + "BuildingToRisk",
        "source_entity": NAMESPACES["dataset"] + "gold_building_risk_profile",
        "target_entity": NAMESPACES["dataset"] + "gold_risk_scoring",
        "join_condition": "occupancy_type, basement_type",
        "cardinality": "N:M",
    },
    {
        "iri": NAMESPACES["relationship"] + "PenetrationToPremiums",
        "source_entity": NAMESPACES["dataset"] + "gold_policy_penetration",
        "target_entity": NAMESPACES["dataset"] + "gold_premium_adequacy",
        "join_condition": "state, year",
        "cardinality": "1:1",
    },
]


# =============================================================================
# KNOWLEDGE GRAPH BUILDER
# =============================================================================

class KnowledgeGraphBuilder:
    """
    Builds the complete Semantic Medallion RDF knowledge graph.

    Replaces the hand-rolled SemanticCatalogBuilder from semantic_web_catalog.py.
    All RDF generation uses maplib's OTTR template engine for:
      - Correct RDF semantics (no string-munging)
      - SPARQL query-ability (via maplib's built-in Oxigraph engine)
      - Native Parquet export (for Unity Catalog Volumes)
      - Standards compliance (SKOS, DCAT, PROV, OWL)
    """

    def __init__(self):
        from semantic.maplib_engine import create_semantic_knowledge_space
        self.sks = create_semantic_knowledge_space(with_default_templates=True)
        self._build_stats: Dict[str, int] = {}
        logger.info("KnowledgeGraphBuilder initialized")

    # -------------------------------------------------------------------------
    # Build from Code Mappings (SME-authored domain knowledge)
    # -------------------------------------------------------------------------

    def build_from_code_mappings(
        self,
        code_mappings: Dict[str, Dict[str, str]],
    ) -> int:
        """
        Convert SME-authored code mappings (config/code_mappings.py) to
        SKOS ConceptSchemes and Concepts in the RDF graph.

        Each code mapping dict (e.g., FLOOD_ZONE_MAPPING) becomes a
        skos:ConceptScheme. Each key-value pair becomes a skos:Concept
        with skos:notation (code) and skos:prefLabel (business meaning).

        Args:
            code_mappings: Dict from config/code_mappings.py (ALL_CODE_MAPPINGS)

        Returns:
            Number of triples generated
        """
        before = self.sks.size

        rows = []
        for scheme_name, mapping in code_mappings.items():
            if not isinstance(mapping, dict):
                continue

            scheme_iri = NAMESPACES["code"] + scheme_name

            for code_value, meaning in mapping.items():
                code_str = str(code_value)
                meaning_str = str(meaning)
                concept_iri = f"{scheme_iri}/{code_str}"

                rows.append({
                    "iri": concept_iri,
                    "notation": code_str,
                    "pref_label": meaning_str,
                    "definition": f"{meaning_str} — coded as '{code_str}' in the '{scheme_name}' vocabulary",
                    "concept_scheme": scheme_iri,
                })

        if not rows:
            logger.warning("No code mapping data to convert")
            return 0

        df = pl.DataFrame(rows)
        template_iri = NAMESPACES["template"] + "CodeConcept"
        count = self.sks.map_dataframe(template_iri, df)
        self._build_stats["code_concepts"] = len(rows)
        logger.info("Built %d code concepts from %d code schemes",
                     len(rows), len({r["concept_scheme"] for r in rows}))
        return count

    # -------------------------------------------------------------------------
    # Build Metrics Catalog
    # -------------------------------------------------------------------------

    def build_metrics_catalog(
        self,
        metrics: List[Dict[str, str]] | None = None,
    ) -> int:
        """
        Build the metric/KPI definition catalog as sm:Metric RDF instances.

        Each metric includes: label, definition, SQL formula, and unit.
        This powers the AI agent's ability to generate correct SQL for
        business questions.

        Args:
            metrics: List of metric defs (uses METRICS_CATALOG if None)

        Returns:
            Number of triples generated
        """
        if metrics is None:
            metrics = METRICS_CATALOG

        rows = []
        for m in metrics:
            rows.append({
                "iri": m["iri"],
                "pref_label": m["pref_label"],
                "definition": m["definition"],
                "formula_sql": m["formula_sql"],
                "unit": m["unit"],
            })

        df = pl.DataFrame(rows)
        template_iri = NAMESPACES["template"] + "MetricDefinition"
        count = self.sks.map_dataframe(template_iri, df)
        self._build_stats["metrics"] = len(rows)
        logger.info("Built %d metric definitions", len(rows))
        return count

    # -------------------------------------------------------------------------
    # Build Dataset Catalog (DCAT)
    # -------------------------------------------------------------------------

    def build_dataset_catalog(
        self,
        datasets: List[Dict[str, str]] | None = None,
    ) -> int:
        """
        Build the DCAT-compliant dataset catalog for all Gold layer tables.

        Each Gold table becomes a dcat:Dataset with:
          - dct:title — Human-readable table name
          - dct:description — What the table contains
          - sm:tableName — The actual Delta table name in Unity Catalog

        Args:
            datasets: List of dataset defs (uses GOLD_TABLE_CATALOG if None)

        Returns:
            Number of triples generated
        """
        if datasets is None:
            datasets = GOLD_TABLE_CATALOG

        rows = []
        for ds in datasets:
            rows.append({
                "iri": ds["iri"],
                "title": ds["title"],
                "description": ds["description"],
                "table_name": ds["table_name"],
            })

        df = pl.DataFrame(rows)
        template_iri = NAMESPACES["template"] + "DCATDataset"
        count = self.sks.map_dataframe(template_iri, df)
        self._build_stats["datasets"] = len(rows)
        logger.info("Built %d DCAT dataset entries", len(rows))
        return count

    # -------------------------------------------------------------------------
    # Build Glossary from Code Mappings (SKOS Concepts for business terms)
    # -------------------------------------------------------------------------

    def build_glossary(
        self,
        glossary_entries: List[Dict[str, str]] | None = None,
    ) -> int:
        """
        Build the business glossary as SKOS Concepts.

        If glossary_entries is not provided, generates a comprehensive
        glossary from the built-in business domain knowledge.

        Args:
            glossary_entries: List of glossary entry defs

        Returns:
            Number of triples generated
        """
        if glossary_entries is None:
            glossary_entries = _build_default_glossary()

        rows = []
        for entry in glossary_entries:
            rows.append({
                "iri": entry["iri"],
                "pref_label": entry["pref_label"],
                "definition": entry["definition"],
                "concept_scheme": entry.get(
                    "concept_scheme",
                    NAMESPACES["glossary"] + "BusinessGlossary",
                ),
            })

        df = pl.DataFrame(rows)
        template_iri = NAMESPACES["template"] + "GlossaryEntry"
        count = self.sks.map_dataframe(template_iri, df)
        self._build_stats["glossary"] = len(rows)
        logger.info("Built %d glossary entries", len(rows))
        return count

    # -------------------------------------------------------------------------
    # Build Entity Relationships
    # -------------------------------------------------------------------------

    def build_relationships(
        self,
        relationships: List[Dict[str, str]] | None = None,
    ) -> int:
        """
        Build entity relationship definitions for join path discovery.

        Each relationship defines:
          - Source and target entities (Gold tables)
          - Join condition (SQL expression or column)
          - Cardinality (1:1, 1:N, N:M)

        Args:
            relationships: List of relationship defs (uses ENTITY_RELATIONSHIPS if None)

        Returns:
            Number of triples generated
        """
        if relationships is None:
            relationships = ENTITY_RELATIONSHIPS

        rows = []
        for rel in relationships:
            rows.append({
                "iri": rel["iri"],
                "source_entity": rel["source_entity"],
                "target_entity": rel["target_entity"],
                "join_condition": rel["join_condition"],
                "cardinality": rel["cardinality"],
            })

        df = pl.DataFrame(rows)
        template_iri = NAMESPACES["template"] + "EntityRelationship"
        count = self.sks.map_dataframe(template_iri, df)
        self._build_stats["relationships"] = len(rows)
        logger.info("Built %d entity relationships", len(rows))
        return count

    # -------------------------------------------------------------------------
    # Full Build
    # -------------------------------------------------------------------------

    def build_all(
        self,
        code_mappings: Dict[str, Dict[str, str]] | None = None,
    ) -> Dict[str, int]:
        """
        Build the complete knowledge graph from all sources.

        Args:
            code_mappings: Optional code mappings (loaded from config if None)

        Returns:
            Dict with build statistics
        """
        if code_mappings is None:
            try:
                from config.code_mappings import ALL_CODE_MAPPINGS
                code_mappings = ALL_CODE_MAPPINGS
            except ImportError:
                logger.warning("Could not import code_mappings — skipping")
                code_mappings = {}

        logger.info("=== Building Semantic Knowledge Graph ===")

        self.build_glossary()
        self.build_from_code_mappings(code_mappings)
        self.build_metrics_catalog()
        self.build_dataset_catalog()
        self.build_relationships()

        self._build_stats["total_triples"] = self.sks.size

        logger.info("=== Knowledge Graph Build Complete ===")
        logger.info("Total triples: %d", self.sks.size)
        for key, val in self._build_stats.items():
            if key != "total_triples":
                logger.info("  %s: %d", key, val)

        return self._build_stats

    # -------------------------------------------------------------------------
    # Validation
    # -------------------------------------------------------------------------

    def validate(self) -> Dict[str, Any]:
        """
        Validate the built knowledge graph using SPARQL-based integrity checks.

        Returns:
            Dict with validation results
        """
        from semantic.shacl_shapes import check_glossary_completeness
        return check_glossary_completeness(self.sks)

    def shacl_validate(self) -> Tuple[bool, str]:
        """
        Run full SHACL validation via pyshacl.

        Returns:
            Tuple of (conforms, report_text)
        """
        from semantic.shacl_shapes import validate_from_sks
        return validate_from_sks(self.sks)

    # -------------------------------------------------------------------------
    # Export
    # -------------------------------------------------------------------------

    def export_all(
        self,
        output_dir: str = ".",
    ) -> Dict[str, str]:
        """
        Export the knowledge graph to all supported formats.

        Args:
            output_dir: Directory for output files

        Returns:
            Dict mapping format to file path
        """
        import os
        output_dir = str(output_dir)
        os.makedirs(output_dir, exist_ok=True)

        files = {}

        ttl_path = os.path.join(output_dir, "semantic_knowledge_graph.ttl")
        self.sks.to_turtle(ttl_path)
        files["turtle"] = ttl_path

        jsonld_path = os.path.join(output_dir, "semantic_knowledge_graph.jsonld")
        self.sks.to_jsonld(jsonld_path)
        files["json-ld"] = jsonld_path

        nt_path = os.path.join(output_dir, "semantic_knowledge_graph.nt")
        self.sks.to_ntriples(nt_path)
        files["ntriples"] = nt_path

        parquet_path = os.path.join(output_dir, "semantic_knowledge_graph.parquet")
        self.sks.to_parquet(parquet_path)
        files["parquet"] = parquet_path

        logger.info("Exported KG to %d formats in %s", len(files), output_dir)
        return files


# =============================================================================
# DEFAULT GLOSSARY — Core business terms
# =============================================================================

def _build_default_glossary() -> List[Dict[str, str]]:
    """Build the comprehensive default business glossary for NFIP analytics."""
    scheme = NAMESPACES["glossary"] + "BusinessGlossary"

    return [
        # Core Insurance Terms
        {
            "iri": NAMESPACES["glossary"] + "LossRatio",
            "pref_label": "Loss Ratio",
            "definition": "The ratio of total claims paid to total premiums earned, expressed as a percentage. A fundamental measure of insurance underwriting profitability. Values above 100% indicate an underwriting loss.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "ClaimsFrequency",
            "pref_label": "Claims Frequency",
            "definition": "The number of claims filed per unit of exposure (typically per 1,000 policies in force) over a specified period. Indicates how often insured events occur.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "AverageSeverity",
            "pref_label": "Average Severity",
            "definition": "The average dollar amount paid per claim. Calculated as total claims paid divided by number of claims. Higher severity suggests more damaging events on average.",
            "concept_scheme": scheme,
        },
        # NFIP-Specific Terms
        {
            "iri": NAMESPACES["glossary"] + "RepetitiveLossProperty",
            "pref_label": "Repetitive Loss Property (RLP)",
            "definition": "A property that has experienced two or more flood insurance claims of at least $1,000 each within a 10-year period. RLPs are targets for FEMA mitigation grants.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "SevereRepetitiveLoss",
            "pref_label": "Severe Repetitive Loss (SRL)",
            "definition": "A property that has experienced either: 4+ claims of $5,000+ each totaling $20,000+, or 2+ claims where the cumulative payments exceed the property value.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "FloodZone",
            "pref_label": "Flood Zone",
            "definition": "A FEMA-designated area on the Flood Insurance Rate Map (FIRM) indicating the level of flood risk. Zones A and V are Special Flood Hazard Areas (SFHA) requiring mandatory insurance.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "CRSClass",
            "pref_label": "CRS Class",
            "definition": "Community Rating System class (1-10) indicating a community's floodplain management practices. Class 1 provides 45% premium discount; Class 10 provides no discount.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "PremiumAdequacy",
            "pref_label": "Premium Adequacy",
            "definition": "The degree to which charged premiums cover expected losses and expenses. Measured as the ratio of premium to expected loss. Values below 1.0 indicate rate inadequacy.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "PolicyPenetration",
            "pref_label": "Policy Penetration Rate",
            "definition": "The percentage of eligible properties within a geography that carry flood insurance. Low penetration indicates a protection gap and potential for adverse selection.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "CommunityRiskIndex",
            "pref_label": "Community Risk Index",
            "definition": "A composite score (0-100) measuring a community's overall flood risk based on: flood zone exposure, historical claims, repetitive loss concentration, CRS rating, and elevation data.",
            "concept_scheme": scheme,
        },
        # Data Architecture Terms
        {
            "iri": NAMESPACES["glossary"] + "MedallionArchitecture",
            "pref_label": "Medallion Architecture",
            "definition": "A data organization pattern using Bronze (raw), Silver (validated), and Gold (aggregated) layers. Extended here with a Semantic layer for RDF knowledge representation.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "SemanticKnowledgeSpace",
            "pref_label": "Semantic Knowledge Space (SKS)",
            "definition": "A Unity Catalog schema containing the RDF knowledge graph, SPARQL endpoint, AI context views, and Agent tool definitions. Bridges business language to data.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "DeltaLake",
            "pref_label": "Delta Lake",
            "definition": "An open-source storage layer that brings ACID transactions, scalable metadata handling, and data versioning to Apache Spark and Databricks. Foundation of the Medallion Architecture.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "UnityCatalog",
            "pref_label": "Unity Catalog",
            "definition": "Databricks' unified governance solution for data and AI assets. Provides fine-grained access control, data lineage, and automated metadata management across all data assets.",
            "concept_scheme": scheme,
        },
        {
            "iri": NAMESPACES["glossary"] + "OTTRTemplate",
            "pref_label": "OTTR Template",
            "definition": "Reasonable Ontology Template — a W3C-standard pattern for mapping tabular data to RDF knowledge graphs. Used by maplib for DataFrames→RDF transformation.",
            "concept_scheme": scheme,
        },
    ]


# =============================================================================
# AUTO-MINTING — Generate catalogs from IRIMinter (Architectural Fix)
# =============================================================================

def auto_mint_gold_table_catalog(table_names: List[str],
                                 titles: Optional[Dict[str, str]] = None,
                                 descriptions: Optional[Dict[str, str]] = None) -> List[Dict[str, str]]:
    """
    Auto-generate the GOLD_TABLE_CATALOG using IRIMinter instead of
    hand-coded IRI strings. This replaces the hardcoded catalog above.

    Args:
        table_names: List of Gold table names (e.g., ["gold_claim_summary", ...])
        titles: Optional dict mapping table_name → human-readable title
        descriptions: Optional dict mapping table_name → description

    Returns:
        List of dataset catalog entries with auto-minted IRIs
    """
    minter = IRIMinter()
    titles = titles or {}
    descriptions = descriptions or {}

    catalog = []
    for name in table_names:
        iri = minter.mint_dataset(name)
        catalog.append({
            "iri": iri.full_iri,
            "title": titles.get(name, name.replace("_", " ").title()),
            "description": descriptions.get(name, f"Gold table: {name}"),
            "table_name": name,
        })

    logger.info("Auto-minted %d Gold table dataset IRIs", len(catalog))
    return catalog


def auto_mint_metrics_catalog(metric_defs: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Auto-generate the METRICS_CATALOG using IRIMinter.

    Args:
        metric_defs: List of metric definition dicts with keys:
            pref_label, definition, formula_sql, unit

    Returns:
        List of metric catalog entries with auto-minted IRIs
    """
    minter = IRIMinter()

    catalog = []
    for m in metric_defs:
        iri = minter.mint_metric(m["pref_label"])
        catalog.append({
            "iri": iri.full_iri,
            "pref_label": m["pref_label"],
            "definition": m["definition"],
            "formula_sql": m["formula_sql"],
            "unit": m.get("unit", ""),
        })

    logger.info("Auto-minted %d metric IRIs", len(catalog))
    return catalog


def auto_mint_relationships(relationships: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Auto-generate ENTITY_RELATIONSHIPS using IRIMinter.

    Args:
        relationships: List of relationship dicts with keys:
            source_entity, target_entity, join_condition, cardinality

    Returns:
        List of relationship entries with auto-minted IRIs
    """
    minter = IRIMinter()

    catalog = []
    for rel in relationships:
        source_name = rel["source_entity"].split("/")[-1]
        target_name = rel["target_entity"].split("/")[-1]
        iri = minter.mint_relationship(source_name, target_name)
        catalog.append({
            "iri": iri.full_iri,
            "source_entity": rel["source_entity"],
            "target_entity": rel["target_entity"],
            "join_condition": rel["join_condition"],
            "cardinality": rel["cardinality"],
        })

    logger.info("Auto-minted %d relationship IRIs", len(catalog))
    return catalog


# =============================================================================
# CONVENIENCE FUNCTION
# =============================================================================

def build_and_export(
    output_dir: str = "./knowledge_graph",
    code_mappings: Dict | None = None,
) -> Tuple[SemanticKnowledgeSpace, Dict[str, int], Dict[str, str]]:
    """
    Convenience: build the full knowledge graph and export to all formats.

    Args:
        output_dir: Directory for exported files
        code_mappings: Optional code mappings from config

    Returns:
        Tuple of (SKS instance, build stats, export file paths)
    """
    builder = KnowledgeGraphBuilder()
    stats = builder.build_all(code_mappings)

    # Validate
    validation = builder.validate()
    stats["validation_passed"] = validation.get("is_valid", False)
    stats["orphan_concepts"] = validation.get("orphan_concepts", 0)

    # Export
    files = builder.export_all(output_dir)

    logger.info("=== Build & Export Complete ===")
    logger.info("Triples: %d", stats.get("total_triples", 0))
    logger.info("Files: %s", list(files.keys()))

    return builder.sks, stats, files
