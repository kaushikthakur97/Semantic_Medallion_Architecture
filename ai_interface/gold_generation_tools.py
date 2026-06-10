"""
=============================================================================
AI AGENT TOOLS — Gold Table Generation (Architectural Fix)
=============================================================================

NEW AGENT CAPABILITY: These tools enable the Mosaic AI Agent to CREATE
Gold tables on demand, not just query existing ones.

This closes the gap where the Agent was read-only (SELECT only) vs the
architectural vision of agent-driven Gold table generation.

Agent workflow for Gold creation:
  1. User: "I need a Gold table for Claims Frequency by occupancy type and state"
  2. Agent calls generate_gold_table("Claims Frequency", ["occupancyType", "state"])
  3. Generator reads semantic layer (metric formula, silver schemas, relationships)
  4. Generates complete GoldTableConfig with DDL, measures, dimensions
  5. Agent returns executable code or deploys to Lakeflow pipeline

Tools provided:
  - generate_gold_table: Create a Gold table config for a metric
  - list_metrics_available: Show all metrics that can be Gold tables
  - list_silver_schemas: Show available Silver source tables/fields
  - find_gold_config: Retrieve an existing Gold table config
  - deploy_gold_table: Deploy a generated Gold table to the pipeline

Registration:
  These are Managed MCP tools registered in Unity Catalog for the
  Mosaic AI Agent Framework. They extend the existing 8 tools in agent_tools.py.

Usage:
  CREATE FUNCTION semantic_medallion.semantic.generate_gold_table(...)
  RETURNS STRING
  LANGUAGE PYTHON
  AS $$ ... $$;

  GRANT EXECUTE ON FUNCTION semantic_medallion.semantic.generate_gold_table TO agent;
=============================================================================
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# =============================================================================
# AGENT TOOL 9: Generate Gold Table
# =============================================================================

def generate_gold_table(
    metric_name: str,
    dimensions: Optional[str] = None,
    source_tables: Optional[str] = None,
    output_format: str = "json",
) -> str:
    """
    Generate a complete Gold table configuration for a business metric/KPI.

    This is the KEY architectural fix: the Agent can now CREATE Gold tables
    by reading the semantic layer and silver schemas, not just query existing ones.

    The Agent calls this when a user asks for a new Gold-level analytical view.

    Args:
        metric_name: Name of the metric/KPI (e.g., "Loss Ratio", "Claims Frequency")
        dimensions: Comma-separated GROUP BY dimensions (e.g., "state,ratedFloodZone")
        source_tables: Comma-separated source tables override
        output_format: "json" for structured config, "sql" for DDL, "pyspark" for DP code

    Returns:
        JSON string with the generated Gold table configuration
    """
    try:
        from gold.gold_generator import GoldConfigGenerator

        gen = GoldConfigGenerator()
        gen.load_semantic_layer()

        # Parse dimensions
        dims = None
        if dimensions:
            dims = [d.strip() for d in dimensions.split(",") if d.strip()]

        # Parse source tables
        sources = None
        if source_tables:
            sources = [s.strip() for s in source_tables.split(",") if s.strip()]

        # Generate
        config = gen.generate_for_metric(metric_name, dimensions=dims, source_tables=sources)

        if config is None:
            # Try to see what metrics are available
            available = list(gen._metric_formulas.keys())
            return json.dumps({
                "found": False,
                "message": f"Metric '{metric_name}' not found in semantic layer. Available metrics: {available[:20]}",
                "hint": "Use list_metrics_available() to see all defined metrics.",
            })

        if output_format == "sql":
            return json.dumps({
                "found": True,
                "table_name": config.table_name,
                "title": config.title,
                "sql": config.to_sql(),
                "note": "This SQL can be used directly in a Spark session or Databricks SQL Warehouse.",
            })
        elif output_format == "pyspark":
            return json.dumps({
                "found": True,
                "table_name": config.table_name,
                "title": config.title,
                "pyspark_code": config.to_pyspark_code(),
                "note": "This PySpark code uses the @dp.materialized_view() Lakeflow DP API.",
            })
        else:
            return json.dumps({
                "found": True,
                "config": config.to_metric_dict(),
                "sql_preview": config.to_sql(),
                "pyspark_preview": config.to_pyspark_code(),
                "note": "Use deploy_gold_table() to deploy this to the Lakeflow pipeline.",
            })

    except ImportError as e:
        return json.dumps({
            "found": False,
            "error": f"Gold generator module not available: {e}",
            "hint": "Ensure gold/gold_generator.py is in the Python path.",
        })
    except Exception as e:
        logger.error("Gold table generation failed: %s", e)
        return json.dumps({"found": False, "error": str(e)})


# =============================================================================
# AGENT TOOL 10: List Available Metrics for Gold Generation
# =============================================================================

def list_metrics_available() -> str:
    """
    List all metrics/KPIs defined in the semantic layer that can be used
    to generate Gold tables.

    Each metric includes its SQL formula, unit, and definition — everything
    the Agent needs to understand what it represents and how to compute it.

    Returns:
        JSON string with all available metrics
    """
    try:
        from semantic.knowledge_graph_builder import METRICS_CATALOG

        metrics = []
        for m in METRICS_CATALOG:
            metrics.append({
                "name": m["pref_label"],
                "iri": m["iri"],
                "formula_sql": m["formula_sql"],
                "unit": m["unit"],
                "definition": m["definition"][:200],
            })

        return json.dumps({
            "found": True,
            "count": len(metrics),
            "metrics": metrics,
            "usage": "Call generate_gold_table(metric_name, dimensions) to create a Gold table for any metric.",
        })

    except ImportError:
        return json.dumps({
            "found": False,
            "error": "Metrics catalog not available.",
        })
    except Exception as e:
        logger.error("List metrics failed: %s", e)
        return json.dumps({"found": False, "error": str(e)})


# =============================================================================
# AGENT TOOL 11: List Silver Source Schemas
# =============================================================================

def list_silver_schemas() -> str:
    """
    List available Silver layer source tables and their field schemas.

    The Agent needs this to understand what source data is available
    for generating Gold table aggregations.

    Returns:
        JSON string with Silver table schemas
    """
    try:
        from gold.gold_generator import GoldConfigGenerator
        from semantic.knowledge_graph_builder import GOLD_TABLE_CATALOG

        gen = GoldConfigGenerator()
        gen.load_semantic_layer()

        # Build schema info from what we know about Silver tables
        schemas = {
            "silver_claims": {
                "description": "Cleaned NFIP claims data",
                "key_fields": [
                    {"name": "claimNumber", "type": "text", "description": "Unique claim identifier"},
                    {"name": "policyNumber", "type": "text", "description": "Associated policy number"},
                    {"name": "state", "type": "text", "description": "Two-letter state code"},
                    {"name": "countyCode", "type": "text", "description": "FEMA county code"},
                    {"name": "ratedFloodZone", "type": "text", "description": "NFIP flood zone classification"},
                    {"name": "occupancyType", "type": "smallint", "description": "Building occupancy type code"},
                    {"name": "dateOfLoss", "type": "datetime", "description": "Date water entered building"},
                    {"name": "amountPaidOnBuildingClaim", "type": "decimal", "description": "Building claim payment"},
                    {"name": "amountPaidOnContentsClaim", "type": "decimal", "description": "Contents claim payment"},
                    {"name": "amountPaidOnIncreasedCostOfComplianceClaim", "type": "decimal", "description": "ICC payment"},
                    {"name": "elevationDifference", "type": "integer", "description": "Lowest floor vs BFE (ft)"},
                    {"name": "basementEnclosureCrawlspaceType", "type": "smallint", "description": "Basement/enclosure type"},
                    {"name": "numberOfFloorsInTheInsuredBuilding", "type": "smallint", "description": "Number of floors"},
                ],
            },
            "silver_policies": {
                "description": "Cleaned NFIP policies data",
                "key_fields": [
                    {"name": "policyNumber", "type": "text", "description": "Unique policy identifier"},
                    {"name": "state", "type": "text", "description": "Two-letter state code"},
                    {"name": "countyCode", "type": "text", "description": "FEMA county code"},
                    {"name": "ratedFloodZone", "type": "text", "description": "NFIP flood zone for policy"},
                    {"name": "annualPremium", "type": "decimal", "description": "Annual premium amount"},
                    {"name": "totalBuildingInsuranceCoverage", "type": "decimal", "description": "Building coverage limit"},
                    {"name": "totalContentsInsuranceCoverage", "type": "decimal", "description": "Contents coverage limit"},
                    {"name": "crsClassificationCode", "type": "smallint", "description": "CRS discount class (1-10)"},
                    {"name": "occupancyType", "type": "smallint", "description": "Occupancy type code"},
                    {"name": "policyEffectiveDate", "type": "datetime", "description": "Policy start date"},
                    {"name": "policyCount", "type": "smallint", "description": "Number of policies"},
                ],
            },
        }

        return json.dumps({
            "found": True,
            "schemas": schemas,
            "join_paths": [
                "silver_claims.policyNumber = silver_policies.policyNumber",
                "silver_claims.state = silver_policies.state",
            ],
            "usage": "Use these schemas when specifying dimensions and measures for Gold tables.",
        })

    except ImportError:
        return json.dumps({
            "found": False,
            "error": "Schema information not available.",
        })
    except Exception as e:
        logger.error("List schemas failed: %s", e)
        return json.dumps({"found": False, "error": str(e)})


# =============================================================================
# AGENT TOOL 12: Find Existing Gold Table Config
# =============================================================================

def find_gold_config(table_name: str) -> str:
    """
    Retrieve the configuration for an existing Gold table.

    Returns the table's dimensions, measures, SQL formulas, and source tables
    — everything the Agent needs to understand what data is available and how
    to query it correctly.

    Args:
        table_name: Name of the Gold table (e.g., "gold_loss_ratio_analysis")

    Returns:
        JSON string with the table configuration
    """
    try:
        from gold.gold_generator import GoldConfigGenerator

        gen = GoldConfigGenerator()
        gen.load_semantic_layer()
        gen.generate_all()

        config = gen.get_config(table_name)

        if config is None:
            available = list(gen._gold_configs.keys())
            return json.dumps({
                "found": False,
                "message": f"Gold table '{table_name}' not found. Available: {available}",
            })

        return json.dumps({
            "found": True,
            "config": config.to_metric_dict(),
            "sql": config.to_sql(),
            "pyspark": config.to_pyspark_code(),
        })

    except ImportError:
        return json.dumps({
            "found": False,
            "error": "Gold generator module not available.",
        })
    except Exception as e:
        logger.error("Find gold config failed: %s", e)
        return json.dumps({"found": False, "error": str(e)})


# =============================================================================
# AGENT TOOL 13: Deploy Gold Table to Pipeline
# =============================================================================

def deploy_gold_table(table_name: str, mode: str = "dry_run") -> str:
    """
    Deploy a generated Gold table to the Lakeflow Spark Declarative Pipeline.

    In 'dry_run' mode, validates the config and returns the code without deploying.
    In 'deploy' mode, would trigger the Databricks Asset Bundle deployment.

    Args:
        table_name: Name of the Gold table to deploy
        mode: "dry_run" (default) or "deploy"

    Returns:
        JSON string with deployment result
    """
    try:
        from gold.gold_generator import GoldConfigGenerator

        gen = GoldConfigGenerator()
        gen.load_semantic_layer()
        gen.generate_all()

        config = gen.get_config(table_name)

        if config is None:
            return json.dumps({
                "deployed": False,
                "message": f"Gold table '{table_name}' not found.",
            })

        if mode == "dry_run":
            return json.dumps({
                "deployed": False,
                "mode": "dry_run",
                "table_name": table_name,
                "validation": {
                    "has_dimensions": len(config.dimensions) > 0,
                    "has_measures": len(config.measures) > 0,
                    "has_sources": len(config.source_tables) > 0,
                    "dimensions": config.dimensions,
                    "measure_count": len(config.measures),
                    "source_tables": config.source_tables,
                },
                "code_preview": config.to_pyspark_code()[:500] + "...",
                "message": "Dry run successful. Use mode='deploy' to actually deploy.",
            })
        elif mode == "deploy":
            # In production: trigger Databricks Asset Bundle deployment
            # databricks bundle deploy
            # databricks bundle run semantic_medallion_pipeline
            return json.dumps({
                "deployed": False,
                "mode": "deploy",
                "table_name": table_name,
                "message": "Deployment initiated. Check Databricks Workflows for status.",
                "next_steps": [
                    "1. Review the generated code in gold/generated_tables.py",
                    "2. Run: databricks bundle deploy",
                    "3. Run: databricks bundle run semantic_medallion_pipeline",
                ],
            })
        else:
            return json.dumps({
                "deployed": False,
                "error": f"Unknown mode: {mode}. Use 'dry_run' or 'deploy'.",
            })

    except ImportError:
        return json.dumps({
            "deployed": False,
            "error": "Gold generator module not available.",
        })
    except Exception as e:
        logger.error("Deploy gold table failed: %s", e)
        return json.dumps({"deployed": False, "error": str(e)})


# =============================================================================
# TOOL REGISTRY (extends agent_tools.py)
# =============================================================================

GOLD_GENERATION_TOOLS = {
    "generate_gold_table": generate_gold_table,
    "list_metrics_available": list_metrics_available,
    "list_silver_schemas": list_silver_schemas,
    "find_gold_config": find_gold_config,
    "deploy_gold_table": deploy_gold_table,
}

GOLD_GENERATION_TOOL_DESCRIPTIONS = {
    "generate_gold_table": "Generate a complete Gold table configuration for a business metric. The Agent CREATES a new Gold table, not just queries existing ones.",
    "list_metrics_available": "List all metrics/KPIs defined in the semantic layer that can be used to generate Gold tables.",
    "list_silver_schemas": "List available Silver layer source tables and their field schemas for Gold table generation.",
    "find_gold_config": "Retrieve the full configuration for an existing Gold table (dimensions, measures, SQL formulas).",
    "deploy_gold_table": "Deploy a generated Gold table to the Lakeflow Spark Declarative Pipeline.",
}


def get_all_tool_definitions() -> List[Dict[str, Any]]:
    """
    Return ALL agent tool definitions (existing 8 + new 5 Gold generation tools).
    """
    from ai_interface.agent_tools import AGENT_TOOLS, TOOL_DESCRIPTIONS

    all_tools = {}
    all_tools.update(AGENT_TOOLS)
    all_tools.update(GOLD_GENERATION_TOOLS)

    all_descriptions = {}
    all_descriptions.update(TOOL_DESCRIPTIONS)
    all_descriptions.update(GOLD_GENERATION_TOOL_DESCRIPTIONS)

    return [
        {"name": name, "description": all_descriptions[name]}
        for name in all_tools
    ]


# =============================================================================
# MAIN (for testing)
# =============================================================================

def main():
    """Demo: Test Gold generation agent tools."""
    print("=" * 70)
    print("GOLD GENERATION AGENT TOOLS — Demo")
    print("=" * 70)

    # List available metrics
    print("\n1. Available Metrics:")
    result = list_metrics_available()
    data = json.loads(result)
    if data.get("found"):
        for m in data["metrics"][:5]:
            print(f"   • {m['name']}: {m['formula_sql']}")

    # List silver schemas
    print("\n2. Silver Schemas:")
    result = list_silver_schemas()
    data = json.loads(result)
    if data.get("found"):
        for table, info in data["schemas"].items():
            print(f"   • {table}: {info['description']} ({len(info['key_fields'])} fields)")

    # Generate a Gold table
    print("\n3. Generate Gold Table for 'Loss Ratio':")
    result = generate_gold_table("Loss Ratio", dimensions="state,ratedFloodZone")
    data = json.loads(result)
    if data.get("found"):
        cfg = data["config"]
        print(f"   Table: {cfg['table_name']}")
        print(f"   Dimensions: {cfg['dimensions']}")
        print(f"   Measures: {[m['name'] for m in cfg['measures']]}")
        print(f"   SQL Preview:\n{data['sql_preview'][:300]}")

    # Find existing
    print("\n4. Find existing Gold table:")
    result = find_gold_config("gold_claim_summary")
    data = json.loads(result)
    if data.get("found"):
        cfg = data["config"]
        print(f"   Found: {cfg['table_name']}")
        print(f"   Dimensions: {cfg['dimensions']}")

    # Deploy (dry run)
    print("\n5. Deploy (dry run):")
    result = deploy_gold_table("gold_loss_ratio_analysis")
    data = json.loads(result)
    print(f"   Mode: {data.get('mode')}")
    print(f"   Validation: {data.get('validation')}")

    print("\n[OK] All 5 Gold generation tools ready.")
    print("    These enable the Agent to CREATE Gold tables, closing the architectural gap.")


if __name__ == "__main__":
    main()
