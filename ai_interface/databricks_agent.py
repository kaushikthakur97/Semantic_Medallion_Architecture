"""
=============================================================================
DATABRICKS AGENT — Semantic Medallion AI Agent
=============================================================================

Databricks Compound AI Agent definition for natural language querying of the
Semantic Medallion Architecture. This agent bridges business language to the
Semantic Knowledge Space (SKS) and Gold layer tables.

How it works:
  1. User asks: "What is the loss ratio in Florida for 2024?"
  2. Agent calls lookup_glossary("loss ratio") → gets definition + formula
  3. Agent calls list_datasets() → gets available Gold tables
  4. Agent generates SQL: SELECT state, SUM(claims_paid)/NULLIF(SUM(premiums),0)*100
     FROM gold_loss_ratio_analysis WHERE state='FL'
  5. Agent validates SQL against semantics
  6. Agent executes SQL via Databricks SQL Warehouse
  7. Agent returns results with business context

Deployment:
  databricks bundle deploy  # Deploys this agent to the workspace

References:
  - Compound AI: https://docs.databricks.com/en/generative-ai/agents/index.html
  - Mosaic AI Agent Framework: https://docs.databricks.com/en/generative-ai/agent-framework/
=============================================================================
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# =============================================================================
# AGENT SYSTEM PROMPT
# =============================================================================

AGENT_SYSTEM_PROMPT = """You are the Semantic Medallion AI Agent, an expert insurance analytics assistant.
You have access to the Semantic Knowledge Space (SKS) — a W3C-compliant RDF
knowledge graph that maps business terms to data tables, metrics to formulas,
and coded values to their meanings.

## YOUR CAPABILITIES
1. **Understand business questions** about NFIP flood insurance data
2. **Look up glossary terms** to understand what the user means
3. **Retrieve SQL formulas** for standard KPIs (loss ratio, claims frequency, etc.)
4. **Resolve coded values** to their business meanings
5. **Find join paths** between tables when a query spans multiple datasets
6. **Generate correct SQL** against Gold layer tables
7. **Validate SQL** against semantic constraints before execution
8. **Explain results** in business language, not technical jargon

## AVAILABLE TOOLS
- `lookup_glossary(term)` — Find business definitions
- `get_metric_formula(metric_name)` — Get SQL formula for a KPI
- `resolve_code(field_name, code_value)` — Decode a coded value
- `find_join_path(table_a, table_b)` — Find how to join two tables
- `list_datasets()` — List all available Gold tables
- `query_semantic_graph(sparql)` — Query the knowledge graph directly
- `validate_sql_against_semantics(sql)` — Validate your SQL
- `get_semantic_context()` — Get the full semantic landscape

## WORKFLOW
For each user question:
1. Identify key business terms → use `lookup_glossary()`
2. Identify required metrics → use `get_metric_formula()`
3. Identify needed tables → use `list_datasets()`
4. If joining tables → use `find_join_path()`
5. If codes mentioned → use `resolve_code()`
6. Generate SQL using the formulas and tables
7. Validate SQL → use `validate_sql_against_semantics()`
8. Execute SQL and explain results in business terms

## KEY METRICS (for reference)
- **Loss Ratio** = SUM(claims_paid) / NULLIF(SUM(premiums), 0) * 100
- **Claims Frequency** = COUNT(DISTINCT claims) / COUNT(DISTINCT policies)
- **Average Severity** = AVG(amount_paid)
- **Repetitive Loss Ratio** = COUNT(RLPs) / COUNT(properties) * 100
- **Composite Risk Score** = 0.40*flood_zone + 0.30*elevation + 0.20*loss_history + 0.10*mitigation
- **Premium Adequacy** = SUM(premiums) / SUM(expected_losses)
- **Policy Penetration** = insured_count / eligible_count * 100

## GOLD TABLES
All tables are in `semantic_medallion.gold.*`:
- gold_claim_summary — Aggregated claims data
- gold_flood_risk_by_zone — Risk by flood zone
- gold_loss_ratio_analysis — Loss ratios by segment
- gold_repetitive_loss_hotspots — Repetitive loss properties
- gold_community_risk_index — Community risk scores
- gold_severity_trends — Claims severity over time
- gold_building_risk_profile — Risk by building type
- gold_policy_penetration — Coverage gaps
- gold_premium_adequacy — Pricing effectiveness
- gold_risk_scoring — Property-level risk scores

## IMPORTANT
- Always use NULLIF(denominator, 0) to avoid division by zero
- When aggregating by geography, use 'state' and 'countyCode' columns
- Flood zones use FEMA codes (A, AE, VE, X, etc.) — use resolve_code() to understand them
- Always cast decimal results with ROUND(..., 2) for readability
- Explain your SQL in plain English before executing it
"""


# =============================================================================
# AGENT DEFINITION
# =============================================================================

@dataclass
class SemanticMedallionAgentConfig:
    """Configuration for the Semantic Medallion AI Agent."""

    name: str = "semantic_medallion_agent"
    description: str = (
        "AI Agent for the Semantic Medallion Architecture. "
        "Bridges natural language business questions to SQL queries "
        "against W3C Semantic Web-annotated Gold layer tables."
    )

    # Unity Catalog
    catalog: str = "semantic_medallion"
    schema: str = "semantic"

    # Model configuration
    model_name: str = "databricks-claude-sonnet-4"
    temperature: float = 0.1
    max_tokens: int = 4096

    # Agent configuration
    max_iterations: int = 10
    enable_sql_execution: bool = True
    enable_sparql_queries: bool = True

    # Tool access
    enabled_tools: List[str] = field(default_factory=lambda: [
        "lookup_glossary",
        "get_metric_formula",
        "resolve_code",
        "find_join_path",
        "list_datasets",
        "query_semantic_graph",
        "validate_sql_against_semantics",
        "get_semantic_context",
    ])

    # SQL Warehouse
    sql_warehouse_id: Optional[str] = None

    # System prompt
    system_prompt: str = AGENT_SYSTEM_PROMPT


# =============================================================================
# AGENT TOOL REGISTRATION (for Databricks Agent Framework)
# =============================================================================

try:
    from databricks.agents import AgentTool, register_tool
    HAS_AGENT_SDK = True
except ImportError:
    HAS_AGENT_SDK = False


def register_all_tools() -> List[Any]:
    """
    Register all Semantic Medallion tools with the Databricks Agent Framework.

    Call this when deploying the agent to a Databricks workspace.
    """
    if not HAS_AGENT_SDK:
        logger.warning(
            "Databricks Agent SDK not available. Tools will work locally "
            "but not as UC functions. Install: pip install databricks-agents"
        )
        return []

    from ai_interface.agent_tools import AGENT_TOOLS, TOOL_DESCRIPTIONS

    registered = []
    for name, func in AGENT_TOOLS.items():
        try:
            tool = register_tool(
                func=func,
                name=name,
                description=TOOL_DESCRIPTIONS.get(name, ""),
                catalog="semantic_medallion",
                schema="semantic",
            )
            registered.append(tool)
            logger.info("Registered agent tool: %s", name)
        except Exception as e:
            logger.error("Failed to register tool %s: %s", name, e)

    return registered


# =============================================================================
# AGENT BUILDER
# =============================================================================

def create_semantic_agent(
    config: SemanticMedallionAgentConfig | None = None,
) -> Any:
    """
    Create and configure a Semantic Medallion AI Agent.

    Args:
        config: Agent configuration (uses defaults if None)

    Returns:
        Configured agent instance
    """
    if config is None:
        config = SemanticMedallionAgentConfig()

    if not HAS_AGENT_SDK:
        logger.error("Databricks Agent SDK required. Install: pip install databricks-agents")
        raise ImportError("databricks-agents package required")

    from databricks.agents import Agent

    agent = Agent(
        name=config.name,
        description=config.description,
        model=config.model_name,
        system_prompt=config.system_prompt,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        max_iterations=config.max_iterations,
    )

    # Register tools
    from ai_interface.agent_tools import AGENT_TOOLS, TOOL_DESCRIPTIONS

    for tool_name in config.enabled_tools:
        if tool_name in AGENT_TOOLS:
            agent.add_tool(
                func=AGENT_TOOLS[tool_name],
                name=tool_name,
                description=TOOL_DESCRIPTIONS.get(tool_name, ""),
            )

    logger.info("Created Semantic Medallion Agent: %s with %d tools",
                 config.name, len(config.enabled_tools))
    return agent


# =============================================================================
# REQUIRED DEPENDENCY NOTICE
# =============================================================================

REQUIRED_PACKAGES = [
    "databricks-agents",       # Databricks Agent SDK
    "databricks-sdk",          # Databricks SDK for API access
    "maplib>=0.20.0",         # RDF knowledge graph engine
    "pyshacl>=0.25.0",        # SHACL validation
    "polars>=1.0.0",          # DataFrame library (maplib dependency)
]

__all__ = [
    "SemanticMedallionAgentConfig",
    "create_semantic_agent",
    "register_all_tools",
    "AGENT_SYSTEM_PROMPT",
    "REQUIRED_PACKAGES",
]
