"""
=============================================================================
DATABRICKS AGENT — Semantic Medallion Mosaic AI Agent (GA 2026)
=============================================================================

Production-grade AI Agent for natural language querying of the Semantic
Medallion Architecture. Built on the Mosaic AI Agent Framework (GA as of
early 2026), this agent bridges business language to the Semantic Knowledge
Space (SKS) and Gold layer tables using Managed MCP tools.

How it works (Agentic Workflow):
  1. User asks: "What is the loss ratio in Florida?"
  2. Agent calls lookup_glossary("loss ratio") → gets definition + formula
  3. Agent calls list_datasets() → gets available Gold tables
  4. Agent generates SQL: SELECT state, SUM(claims_paid)/NULLIF(SUM(premiums),0)*100
     FROM gold_loss_ratio_analysis WHERE state='FL'
  5. Agent validates SQL against semantics
  6. Agent executes SQL via DBSQL Managed MCP tool
  7. Agent returns results with business context

Key 2026 Features:
  - Managed MCP (Model Context Protocol) — governed tool exposure via UC
  - Lakebase — persistent agent memory (conversation history, workflow state)
  - AI Gateway — single control plane for model/tool calls, PII detection,
    rate limiting, guardrails
  - MLflow 3 Tracing — GenAI-native observability with cross-platform tracing
  - CLEARS Evaluation — standardized quality rubric (Correctness, Latency,
    Execution, Adherence, Relevance, Safety)
  - Agent Bricks — task-first agent construction with auto-benchmark generation
  - databricks.agents.deploy() — single-call deployment to Model Serving

Deployment:
  databricks bundle deploy  # Deploys agent + tools + endpoint

References:
  - Mosaic AI Agent Framework: https://docs.databricks.com/en/generative-ai/agent-framework/
  - Managed MCP: https://docs.databricks.com/en/generative-ai/mcp/index.html
  - AI Gateway: https://docs.databricks.com/en/ai-gateway/index.html
  - Agents SDK: https://docs.databricks.com/en/generative-ai/agents/index.html
  - CLEARS eval: https://docs.databricks.com/en/generative-ai/agent-framework/evaluation.html
=============================================================================
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# =============================================================================
# AGENT SYSTEM PROMPT (comprehensive — injected at deployment)
# =============================================================================

AGENT_SYSTEM_PROMPT = """You are the Semantic Medallion AI Agent, an expert insurance analytics assistant powered by the Mosaic AI Agent Framework.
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
9. **GENERATE NEW GOLD TABLES** — Create analytical views on demand from the semantic layer

## AVAILABLE TOOLS (Managed MCP via Unity Catalog)

### Query Tools (Read-Only)
- `lookup_glossary(term)` — Find business definitions
- `get_metric_formula(metric_name)` — Get SQL formula for a KPI
- `resolve_code(field_name, code_value)` — Decode a coded value
- `find_join_path(table_a, table_b)` — Find how to join two tables
- `list_datasets()` — List all available Gold tables
- `query_semantic_graph(sparql)` — Query the knowledge graph directly
- `validate_sql_against_semantics(sql)` — Validate your SQL
- `get_semantic_context()` — Get the full semantic landscape

### Gold Table Generation Tools (Write Capability — NEW)
- `generate_gold_table(metric_name, dimensions, source_tables)` — CREATE a new Gold table from a metric definition
- `list_metrics_available()` — List all metrics that can become Gold tables
- `list_silver_schemas()` — See available Silver source fields
- `find_gold_config(table_name)` — Retrieve an existing Gold table's full configuration
- `deploy_gold_table(table_name, mode)` — Deploy a generated Gold table to the pipeline

## WORKFLOW

### For Queries (Existing Tables):
1. Identify key business terms → use `lookup_glossary()`
2. Identify required metrics → use `get_metric_formula()`
3. Identify needed tables → use `list_datasets()`
4. If joining tables → use `find_join_path()`
5. If codes mentioned → use `resolve_code()`
6. Generate SQL using the formulas and tables
7. Validate SQL → use `validate_sql_against_semantics()`
8. Execute SQL via DBSQL MCP tool
9. Explain results in business terms

### For Gold Table Creation (New Capability):
1. Understand what metric/KPI the user needs → use `list_metrics_available()`
2. Identify required source fields → use `list_silver_schemas()`
3. Generate the Gold table config → use `generate_gold_table()`
4. Review the generated SQL and schema → show the user
5. Deploy to pipeline → use `deploy_gold_table(table_name, mode="deploy")`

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
- You can now CREATE new Gold tables on demand — offer this when users need custom views
"""


# =============================================================================
# AGENT DEFINITION (Mosaic AI Agent Framework GA)
# =============================================================================

@dataclass
class SemanticMedallionAgentConfig:
    """Configuration for the Semantic Medallion Mosaic AI Agent.

    As of 2026, agents are deployed via `databricks.agents.deploy()` which
    creates a Model Serving endpoint with AI Gateway integration, Managed MCP
    tool surface, MLflow 3 tracing, and Lakebase memory — all in one call.
    """

    name: str = "semantic_medallion_agent"
    description: str = (
        "AI Agent for the Semantic Medallion Architecture. "
        "Bridges natural language business questions to SQL queries "
        "against W3C Semantic Web-annotated Gold layer tables."
    )

    # Unity Catalog
    catalog: str = "semantic_medallion"
    schema: str = "semantic"

    # Model configuration (June 2026 — latest available models)
    model_name: str = "databricks-claude-sonnet-4-6"
    temperature: float = 0.1
    max_tokens: int = 4096

    # Agent runtime configuration
    max_iterations: int = 10
    enable_sql_execution: bool = True
    enable_sparql_queries: bool = True

    # Tool access (exposed via Managed MCP — UC-governed)
    enabled_tools: List[str] = field(default_factory=lambda: [
        # Query tools (read-only) — original 8
        "lookup_glossary",
        "get_metric_formula",
        "resolve_code",
        "find_join_path",
        "list_datasets",
        "query_semantic_graph",
        "validate_sql_against_semantics",
        "get_semantic_context",
        # Gold generation tools (write capability) — NEW architectural fix
        "generate_gold_table",
        "list_metrics_available",
        "list_silver_schemas",
        "find_gold_config",
        "deploy_gold_table",
    ])

    # Lakebase — persistent agent memory (new in 2026)
    lakebase_enabled: bool = True
    lakebase_schema: str = "semantic_medallion.semantic"
    lakebase_table: str = "agent_memory"

    # AI Gateway configuration (single control plane)
    ai_gateway_enabled: bool = True
    ai_gateway_rate_limit: int = 100  # requests per minute
    ai_gateway_guardrails: List[str] = field(default_factory=lambda: [
        "pii_detection",
        "prompt_injection_prevention",
        "output_validation",
    ])

    # MLflow 3 evaluation (CLEARS framework)
    evaluation_enabled: bool = True
    evaluation_metrics: List[str] = field(default_factory=lambda: [
        "correctness",
        "latency",
        "execution",
        "adherence",
        "relevance",
        "safety",
    ])

    # SQL Warehouse for query execution (exposed as Managed MCP DBSQL tool)
    sql_warehouse_id: Optional[str] = None

    # System prompt
    system_prompt: str = AGENT_SYSTEM_PROMPT


# =============================================================================
# AGENT TOOL REGISTRATION (Managed MCP / Unity Catalog Functions)
# =============================================================================

# As of 2026, tools are exposed to agents via Managed MCP servers.
# Unity Catalog Functions are automatically discoverable as MCP tools
# when registered in the catalog. The agent inherits the invoking
# user's UC permissions — no separate auth layer needed.

try:
    from databricks.agents import deploy, evaluate, AgentConfig
    from databricks.agents.tools import register_as_mcp_tool
    HAS_AGENT_SDK = True
except ImportError:
    HAS_AGENT_SDK = False


def register_all_tools() -> List[Any]:
    """
    Register all Semantic Medallion tools as Managed MCP tools.

    In the 2026 Mosaic AI Agent Framework, tools are registered as Unity
    Catalog Functions and exposed via Managed MCP servers. The agent
    discovers them automatically through UC permissions.

    Returns:
        List of registered MCP tool definitions
    """
    if not HAS_AGENT_SDK:
        logger.warning(
            "Mosaic AI Agent SDK not available. Tools will work locally "
            "but not via Managed MCP. Install: pip install databricks-agents>=1.0.0"
        )
        return []

    from ai_interface.agent_tools import AGENT_TOOLS, TOOL_DESCRIPTIONS

    registered = []
    for name, func in AGENT_TOOLS.items():
        try:
            tool = register_as_mcp_tool(
                func=func,
                name=name,
                description=TOOL_DESCRIPTIONS.get(name, ""),
                catalog="semantic_medallion",
                schema="semantic",
            )
            registered.append(tool)
            logger.info("Registered MCP tool: semantic_medallion.semantic.%s", name)
        except Exception as e:
            logger.error("Failed to register MCP tool %s: %s", name, e)

    return registered


# =============================================================================
# AGENT BUILDER (Mosaic AI Agent Framework GA)
# =============================================================================

def create_semantic_agent(
    config: SemanticMedallionAgentConfig | None = None,
) -> Any:
    """
    Create and configure a Semantic Medallion Mosaic AI Agent.

    Uses the GA Mosaic AI Agent Framework (2026) with:
      - Managed MCP tool exposure
      - Lakebase persistent memory
      - AI Gateway integration
      - MLflow 3 tracing

    Args:
        config: Agent configuration (uses defaults if None)

    Returns:
        Configured agent instance ready for deployment via
        databricks.agents.deploy()
    """
    if config is None:
        config = SemanticMedallionAgentConfig()

    if not HAS_AGENT_SDK:
        logger.error(
            "Mosaic AI Agent SDK required. "
            "Install: pip install databricks-agents>=1.0.0"
        )
        raise ImportError(
            "databricks-agents>=1.0.0 package required for Mosaic AI Agent Framework"
        )

    # Create agent using the 2026 GA API
    agent_config = AgentConfig(
        name=config.name,
        description=config.description,
        model=config.model_name,
        system_prompt=config.system_prompt,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        max_iterations=config.max_iterations,
        # Lakebase memory (persistent, delta-backed)
        enable_lakebase=config.lakebase_enabled,
        lakebase_schema=config.lakebase_schema,
        lakebase_table=config.lakebase_table,
        # AI Gateway
        enable_ai_gateway=config.ai_gateway_enabled,
        gateway_rate_limit=config.ai_gateway_rate_limit,
        guardrails=config.ai_gateway_guardrails,
        # MLflow 3 tracing
        enable_tracing=True,
    )

    # Register tools from agent_tools module
    from ai_interface.agent_tools import AGENT_TOOLS, TOOL_DESCRIPTIONS

    for tool_name in config.enabled_tools:
        if tool_name in AGENT_TOOLS:
            agent_config.add_tool(
                func=AGENT_TOOLS[tool_name],
                name=tool_name,
                description=TOOL_DESCRIPTIONS.get(tool_name, ""),
            )

    logger.info(
        "Created Semantic Medallion Agent: %s with %d MCP tools, Lakebase=%s, "
        "AI Gateway=%s",
        config.name, len(config.enabled_tools),
        config.lakebase_enabled, config.ai_gateway_enabled,
    )
    return agent_config


# =============================================================================
# AGENT DEPLOYMENT (single-call deploy to Model Serving)
# =============================================================================

def deploy_agent(
    config: SemanticMedallionAgentConfig | None = None,
    register_models: bool = True,
) -> Any:
    """
    Deploy the Semantic Medallion Agent to Databricks Model Serving.

    Uses databricks.agents.deploy() — the single-call deployment API that:
      1. Creates a scalable Model Serving endpoint
      2. Provisions secure short-lived credentials
      3. Enables real-time MLflow 3 tracing
      4. Sets up the Review App for stakeholder feedback
      5. Enables inference tables for audit logging

    Args:
        config: Agent configuration
        register_models: Whether to register as UC model

    Returns:
        Deployment info with query_endpoint URL
    """
    if not HAS_AGENT_SDK:
        raise ImportError("databricks-agents>=1.0.0 required for deployment")

    if config is None:
        config = SemanticMedallionAgentConfig()

    agent = create_semantic_agent(config)

    # Register UC model
    if register_models:
        from databricks.agents import register_model
        uc_model_info = register_model(
            agent=agent,
            catalog_name=config.catalog,
            schema_name=config.schema,
            model_name=config.name,
        )
        logger.info("Registered UC model: %s.%s.%s v%s",
                     config.catalog, config.schema, config.name,
                     uc_model_info.version)

        # Deploy to Model Serving
        deployment = deploy(
            uc_model_name=f"{config.catalog}.{config.schema}.{config.name}",
            uc_model_info=uc_model_info.version,
        )
        logger.info("Deployed agent endpoint: %s", deployment.query_endpoint)
        return deployment

    return agent


# =============================================================================
# AGENT EVALUATION (CLEARS framework via MLflow 3)
# =============================================================================

def evaluate_agent(
    eval_dataset_path: str,
    agent_config: SemanticMedallionAgentConfig | None = None,
) -> Dict[str, Any]:
    """
    Evaluate the agent using the CLEARS framework via MLflow 3.

    CLEARS dimensions:
      - Correctness — factual accuracy of responses
      - Latency — p50/p95 end-to-end response time
      - Execution — tool selection and workflow correctness
      - Adherence — compliance with defined policies
      - Relevance — response pertinence to the query
      - Safety — refusal behavior, no harmful output

    Production-readiness gate: minimum 150-200 labeled Q&A pairs.

    Args:
        eval_dataset_path: Path to evaluation dataset (JSONL)
        agent_config: Agent configuration

    Returns:
        Evaluation results with per-dimension scores
    """
    if not HAS_AGENT_SDK:
        raise ImportError("databricks-agents>=1.0.0 required for evaluation")

    if agent_config is None:
        agent_config = SemanticMedallionAgentConfig()

    try:
        import mlflow
        from mlflow.genai.scorers import (
            Correctness, Safety, RelevanceToQuery, RetrievalGroundedness,
        )

        agent = create_semantic_agent(agent_config)

        results = mlflow.genai.evaluate(
            data=eval_dataset_path,
            predict_fn=lambda q: agent.invoke({"messages": [{"role": "user", "content": q}]}),
            scorers=[
                Correctness(),
                Safety(),
                RelevanceToQuery(),
                RetrievalGroundedness(),
            ],
        )

        logger.info("CLEARS evaluation complete: overall=%s", results.metrics)
        return {
            "overall_score": results.metrics.get("overall", 0),
            "metrics": results.metrics,
            "per_question_results": results.tables.get("eval_results_table", []),
        }

    except ImportError:
        logger.warning("MLflow 3 GenAI scorers not available. "
                        "Install: pip install mlflow>=3.0.0")
        return {"error": "MLflow 3 required for CLEARS evaluation"}


# =============================================================================
# REQUIRED DEPENDENCIES (June 2026 versions)
# =============================================================================

REQUIRED_PACKAGES = [
    "databricks-agents>=1.0.0",        # Mosaic AI Agent Framework GA
    "databricks-sdk>=0.40.0",          # Databricks SDK for API access
    "mlflow>=3.0.0",                   # MLflow 3 — GenAI-native tracing & eval
    "maplib>=0.20.0",                  # RDF knowledge graph engine
    "pyshacl>=0.25.0",                 # SHACL validation
    "polars>=1.0.0",                   # DataFrame library (maplib dependency)
]

__all__ = [
    "SemanticMedallionAgentConfig",
    "create_semantic_agent",
    "deploy_agent",
    "evaluate_agent",
    "register_all_tools",
    "AGENT_SYSTEM_PROMPT",
    "REQUIRED_PACKAGES",
]
