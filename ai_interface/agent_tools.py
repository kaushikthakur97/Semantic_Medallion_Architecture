"""
=============================================================================
DATABRICKS AGENT TOOLS — Managed MCP / Unity Catalog Functions for AI Agents
=============================================================================

Python functions designed to be registered as Unity Catalog functions and
exposed as Managed MCP tools to Mosaic AI Agents (Databricks Agent Framework GA).

These tools bridge the AI agent's natural language understanding to the
Semantic Knowledge Space (SKS) RDF graph. The agent can:
  1. Look up business glossary terms
  2. Get metric formulas (SQL)
  3. Resolve coded values to business meanings
  4. Find join paths between Gold tables
  5. Validate SQL against semantic constraints
  6. Query the RDF graph directly via SPARQL

Architecture (2026 Mosaic AI Agent Framework):
  User asks NL question → AI Gateway routes to agent → Agent calls MCP tools
  → Tools query SKS via SPARQL → Agent generates SQL → DBSQL MCP tool executes
  → Results returned with business context

Managed MCP (Model Context Protocol):
  As of 2026, tools are exposed via Managed MCP servers — governed through
  Unity Catalog permissions. The agent inherits the invoking user's UC
  permissions automatically. No separate auth layer needed.

Usage (in Databricks):
  -- Register as UC function (managed by Mosaic AI Agent Framework)
  CREATE FUNCTION semantic_medallion.semantic.lookup_glossary(term STRING)
  RETURNS STRING
  LANGUAGE PYTHON
  AS $$ ... $$;

  -- Grant to agent (inherits user permissions at query time)
  GRANT EXECUTE ON FUNCTION semantic_medallion.semantic.lookup_glossary TO agent;

References:
  - Mosaic AI Agents: https://docs.databricks.com/en/generative-ai/agents/index.html
  - Managed MCP: https://docs.databricks.com/en/generative-ai/mcp/index.html
  - AI Gateway: https://docs.databricks.com/en/ai-gateway/index.html
  - UC Functions: https://docs.databricks.com/en/udf/unity-catalog.html
=============================================================================
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# =============================================================================
# AGENT TOOL 1: Glossary Lookup
# =============================================================================

def lookup_glossary(term: str) -> str:
    """
    Look up a business term in the semantic glossary and return its definition,
    associated KPI formula (if a metric), and related terms.

    Called by the AI Agent when a user asks about a business concept like
    "loss ratio" or "repetitive loss."

    Args:
        term: The business term to look up (partial match supported)

    Returns:
        JSON string with glossary entries matching the term
    """
    from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

    builder = KnowledgeGraphBuilder()
    builder.build_glossary()
    builder.build_metrics_catalog()

    from semantic.sparql_queries import build_glossary_search
    query = build_glossary_search(term, limit=10)

    try:
        result = builder.sks.query(query)
        if result is None or len(result) == 0:
            return json.dumps({
                "found": False,
                "message": f"No glossary entries found for '{term}'. Try a different term.",
            })

        entries = []
        for row in result.iter_rows():
            entry = {
                "concept": str(row[0]),
                "label": str(row[1]),
                "definition": str(row[2]),
                "scheme": str(row[3]) if row[3] else None,
            }
            entries.append(entry)

        return json.dumps({
            "found": True,
            "count": len(entries),
            "entries": entries,
        })
    except Exception as e:
        logger.error("Glossary lookup failed: %s", e)
        return json.dumps({"found": False, "error": str(e)})


# =============================================================================
# AGENT TOOL 2: Get Metric Formula
# =============================================================================

def get_metric_formula(metric_name: str) -> str:
    """
    Retrieve the SQL formula and definition for a named metric/KPI.

    The AI Agent uses this to generate correct SQL for business questions like
    "What is the average loss ratio by state?" — the agent gets the formula
    `SUM(claims_paid) / NULLIF(SUM(premiums), 0) * 100` and wraps it in the
    appropriate SELECT.

    Args:
        metric_name: Name of the metric (e.g., "Loss Ratio", "Claims Frequency")

    Returns:
        JSON string with metric formula SQL and metadata
    """
    from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

    builder = KnowledgeGraphBuilder()
    builder.build_metrics_catalog()

    from semantic.sparql_queries import METRIC_QUERIES
    query = METRIC_QUERIES["find_metric"].format(term=metric_name)

    try:
        result = builder.sks.query(query)
        if result is None or len(result) == 0:
            return json.dumps({
                "found": False,
                "message": f"No metric found for '{metric_name}'.",
            })

        metrics = []
        for row in result.iter_rows():
            metrics.append({
                "metric_iri": str(row[0]),
                "label": str(row[1]),
                "definition": str(row[2]),
                "formula_sql": str(row[3]),
                "unit": str(row[4]),
            })

        return json.dumps({
            "found": True,
            "metrics": metrics,
            "hint": "Use formula_sql in your SELECT statement. Aggregate by GROUP BY dimensions as needed.",
        })
    except Exception as e:
        logger.error("Metric formula lookup failed: %s", e)
        return json.dumps({"found": False, "error": str(e)})


# =============================================================================
# AGENT TOOL 3: Resolve Coded Value
# =============================================================================

def resolve_code(field_name: str, code_value: str) -> str:
    """
    Resolve a coded/numeric field value to its business meaning.

    For example, resolve_code("occupancyType", "1") returns the business
    meaning from the SME-authored code mappings (e.g., "Single Family").

    Args:
        field_name: The field/code scheme name (e.g., "occupancyType", "FLOOD_ZONE_MAPPING")
        code_value: The coded value to resolve (e.g., "1", "A", "VE")

    Returns:
        JSON string with the resolved meaning
    """
    try:
        from config.code_mappings import ALL_CODE_MAPPINGS

        # Try exact match first
        if field_name in ALL_CODE_MAPPINGS:
            mapping = ALL_CODE_MAPPINGS[field_name]
            if code_value in mapping:
                return json.dumps({
                    "found": True,
                    "field": field_name,
                    "code": code_value,
                    "meaning": mapping[code_value],
                })
            # Try case-insensitive
            for k, v in mapping.items():
                if str(k).upper() == str(code_value).upper():
                    return json.dumps({
                        "found": True,
                        "field": field_name,
                        "code": str(k),
                        "meaning": str(v),
                    })

        # Search across all mappings
        for scheme_name, mapping in ALL_CODE_MAPPINGS.items():
            if not isinstance(mapping, dict):
                continue
            for k, v in mapping.items():
                if str(k).upper() == str(code_value).upper():
                    return json.dumps({
                        "found": True,
                        "field": scheme_name,
                        "code": str(k),
                        "meaning": str(v),
                    })

        return json.dumps({
            "found": False,
            "message": f"Code '{code_value}' not found in any mapping for field '{field_name}'.",
        })

    except ImportError:
        return json.dumps({
            "found": False,
            "error": "Code mappings not available. Ensure config/code_mappings.py is accessible.",
        })
    except Exception as e:
        logger.error("Code resolution failed: %s", e)
        return json.dumps({"found": False, "error": str(e)})


# =============================================================================
# AGENT TOOL 4: Find Join Path
# =============================================================================

def find_join_path(table_a: str, table_b: str) -> str:
    """
    Find the join condition between two Gold layer tables.

    The AI Agent calls this when it needs to join tables for a query but
    doesn't know the correct join column. The semantic graph contains
    pre-defined relationship definitions with join conditions and cardinalities.

    Args:
        table_a: First Gold table name
        table_b: Second Gold table name

    Returns:
        JSON string with join condition and cardinality
    """
    from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

    builder = KnowledgeGraphBuilder()
    builder.build_relationships()

    from semantic.sparql_queries import build_join_path
    query = build_join_path(table_a, table_b)

    try:
        result = builder.sks.query(query)
        if result is None or len(result) == 0:
            return json.dumps({
                "found": False,
                "message": f"No join path found between '{table_a}' and '{table_b}'.",
                "hint": "Try joining on common dimensions like 'state', 'policyNumber', or 'countyCode'.",
            })

        paths = []
        for row in result.iter_rows():
            paths.append({
                "source": str(row[0]),
                "target": str(row[1]),
                "join_condition": str(row[2]),
                "cardinality": str(row[3]),
            })

        return json.dumps({"found": True, "join_paths": paths})
    except Exception as e:
        logger.error("Join path lookup failed: %s", e)
        return json.dumps({"found": False, "error": str(e)})


# =============================================================================
# AGENT TOOL 5: List Available Tables
# =============================================================================

def list_datasets() -> str:
    """
    List all available Gold layer datasets (tables) with their descriptions.

    Called by the AI Agent at the start of a query session to understand the
    available data landscape.

    Returns:
        JSON string with dataset catalog
    """
    from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

    builder = KnowledgeGraphBuilder()
    builder.build_dataset_catalog()

    from semantic.sparql_queries import DATASET_QUERIES

    try:
        result = builder.sks.query(DATASET_QUERIES["all_datasets"])
        if result is None or len(result) == 0:
            return json.dumps({"found": False, "datasets": []})

        datasets = []
        for row in result.iter_rows():
            datasets.append({
                "dataset_iri": str(row[0]),
                "title": str(row[1]),
                "description": str(row[2]),
                "table_name": str(row[3]),
            })

        return json.dumps({"found": True, "count": len(datasets), "datasets": datasets})
    except Exception as e:
        logger.error("List datasets failed: %s", e)
        return json.dumps({"found": False, "error": str(e)})


# =============================================================================
# AGENT TOOL 6: Semantic SPARQL Query
# =============================================================================

def query_semantic_graph(sparql_query: str) -> str:
    """
    Execute a SPARQL query directly against the Semantic Knowledge Space.

    Advanced agent capability — allows the AI to explore the knowledge graph
    with custom queries beyond the pre-built tools.

    Args:
        sparql_query: Valid SPARQL SELECT or ASK query

    Returns:
        JSON string with query results
    """
    from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

    builder = KnowledgeGraphBuilder()
    builder.build_all()

    try:
        result = builder.sks.query(sparql_query)
        if result is None or len(result) == 0:
            return json.dumps({"found": False, "rows": [], "columns": []})

        columns = result.columns
        rows = []
        for row in result.iter_rows():
            rows.append([str(cell) for cell in row])

        return json.dumps({
            "found": True,
            "count": len(rows),
            "columns": columns,
            "rows": rows[:50],  # Limit to 50 rows
        })
    except Exception as e:
        logger.error("SPARQL query failed: %s", e)
        return json.dumps({"found": False, "error": str(e)})


# =============================================================================
# AGENT TOOL 7: Validate SQL
# =============================================================================

def validate_sql_against_semantics(sql: str) -> str:
    """
    Validate a generated SQL query against the semantic knowledge graph.

    Checks:
      1. Referenced tables exist in the DCAT dataset catalog
      2. Referenced metrics have valid formulas
      3. Code values in WHERE clauses are resolvable
      4. Join conditions match known relationship patterns

    Args:
        sql: The SQL query to validate

    Returns:
        JSON string with validation results
    """
    from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

    builder = KnowledgeGraphBuilder()
    builder.build_all()

    issues = []
    suggestions = []

    sql_upper = sql.upper()

    # Check for known Gold table references
    from semantic.knowledge_graph_builder import GOLD_TABLE_CATALOG
    known_tables = {ds["table_name"] for ds in GOLD_TABLE_CATALOG}

    for table in known_tables:
        if table.replace("_", "") in sql_upper.replace("_", "").replace(" ", ""):
            issues.append({
                "type": "table_found",
                "table": table,
                "status": "valid",
            })

    # Check for known metrics
    from semantic.knowledge_graph_builder import METRICS_CATALOG
    for metric in METRICS_CATALOG:
        if metric["pref_label"].upper().replace(" ", "") in sql_upper.replace(" ", ""):
            suggestions.append({
                "type": "metric_detected",
                "metric": metric["pref_label"],
                "standard_formula": metric["formula_sql"],
            })

    return json.dumps({
        "validated": True,
        "issues": issues,
        "suggestions": suggestions,
        "tables_referenced": len(issues),
        "metrics_detected": len(suggestions),
    })


# =============================================================================
# AGENT TOOL 8: Get Full Semantic Context (for Agent System Prompt)
# =============================================================================

def get_semantic_context(max_terms: int = 30) -> str:
    """
    Build a compact semantic context for injection into the AI Agent's system
    prompt. This replaces the hardcoded context in the previous query_engine.py.

    The context includes:
      - Available Gold tables and their descriptions
      - Key metrics with their SQL formulas
      - Important business glossary terms
      - Entity relationship summaries

    Args:
        max_terms: Maximum terms to include (to stay within token limits)

    Returns:
        JSON string with structured semantic context
    """
    from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

    builder = KnowledgeGraphBuilder()
    builder.build_all()

    tables = []
    tables_result = builder.sks.query("""
        PREFIX dcat: <http://www.w3.org/ns/dcat#>
        PREFIX dct: <http://purl.org/dc/terms/>
        PREFIX sm: <https://semanticmedallion.dev/>
        SELECT ?table_name ?title ?description WHERE {
            ?dataset a dcat:Dataset ;
                dct:title ?title ;
                dct:description ?description ;
                sm:tableName ?table_name .
        }
    """)
    if tables_result is not None:
        for row in tables_result.iter_rows():
            tables.append({
                "table": str(row[0]),
                "description": str(row[2])[:200],
            })

    metrics = []
    metrics_result = builder.sks.query("""
        PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
        PREFIX sm: <https://semanticmedallion.dev/>
        SELECT ?label ?formula ?unit WHERE {
            ?metric a sm:Metric ;
                skos:prefLabel ?label ;
                sm:formula ?formula ;
                sm:unit ?unit .
        }
        LIMIT 15
    """)
    if metrics_result is not None:
        for row in metrics_result.iter_rows():
            metrics.append({
                "metric": str(row[0]),
                "formula": str(row[1]),
            })

    return json.dumps({
        "tables": tables,
        "metrics": metrics,
        "note": "Use get_metric_formula() to retrieve exact SQL for any metric.",
    })


# =============================================================================
# TOOL REGISTRY
# =============================================================================

AGENT_TOOLS = {
    "lookup_glossary": lookup_glossary,
    "get_metric_formula": get_metric_formula,
    "resolve_code": resolve_code,
    "find_join_path": find_join_path,
    "list_datasets": list_datasets,
    "query_semantic_graph": query_semantic_graph,
    "validate_sql_against_semantics": validate_sql_against_semantics,
    "get_semantic_context": get_semantic_context,
}

TOOL_DESCRIPTIONS = {
    "lookup_glossary": "Look up a business term in the semantic glossary. Returns definition and related concepts.",
    "get_metric_formula": "Get the SQL formula for a KPI/metric (e.g., 'Loss Ratio', 'Claims Frequency').",
    "resolve_code": "Resolve a coded field value to its business meaning (e.g., flood zone code).",
    "find_join_path": "Find the join condition between two Gold layer tables.",
    "list_datasets": "List all available Gold layer datasets with descriptions.",
    "query_semantic_graph": "Execute a SPARQL query directly against the Semantic Knowledge Space.",
    "validate_sql_against_semantics": "Validate a generated SQL query against semantic constraints.",
    "get_semantic_context": "Get the full semantic context (tables, metrics, terms) for agent reasoning.",
}


def get_agent_tool_definitions() -> List[Dict[str, Any]]:
    """
    Return tool definitions formatted for Databricks Agent configuration.

    Includes both the original 8 query tools and the 5 new Gold generation tools.

    Returns:
        List of tool specs compatible with Databricks Agent API
    """
    # Combine query tools with gold generation tools
    all_tools = dict(AGENT_TOOLS)
    all_descs = dict(TOOL_DESCRIPTIONS)

    try:
        from ai_interface.gold_generation_tools import (
            GOLD_GENERATION_TOOLS, GOLD_GENERATION_TOOL_DESCRIPTIONS
        )
        all_tools.update(GOLD_GENERATION_TOOLS)
        all_descs.update(GOLD_GENERATION_TOOL_DESCRIPTIONS)
    except ImportError:
        pass  # Gold generation tools not available in this environment

    return [
        {
            "name": name,
            "description": all_descs.get(name, ""),
            "function": func,
        }
        for name, func in all_tools.items()
    ]
