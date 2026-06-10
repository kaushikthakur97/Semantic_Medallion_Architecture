"""
=============================================================================
Semantic Medallion Architecture — Central Configuration
=============================================================================

This module is the SINGLE SOURCE OF TRUTH for all configuration in the
Semantic Medallion Architecture. It reads from environment variables
(.env file) and provides structured configuration objects for every layer.

Principles:
  1. No hardcoded values anywhere in the codebase — everything flows from here.
  2. Environment-specific config (dev/staging/prod) via env variables.
  3. Databricks and local mode both supported with automatic detection.

Semantic Web Standards Used:
  - DCAT (Data Catalog Vocabulary): W3C standard for describing data catalogs.
    Used to model our Gold tables as dcat:Dataset entities with rich metadata.
  - RDF (Resource Description Framework): W3C standard for representing
    semantic relationships as subject-predicate-object triples. Used in our
    semantic layer to formally define entity relationships.
  - SKOS (Simple Knowledge Organization System): W3C standard for knowledge
    organization. Used for our business glossary taxonomy.
  - IRI (Internationalized Resource Identifiers): Unique, globally-scoped
    identifiers for every semantic entity per W3C Linked Data principles.
=============================================================================
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Literal

# ---------------------------------------------------------------------------
# Environment Loading
# ---------------------------------------------------------------------------
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
if ENV_FILE.exists():
    load_dotenv(ENV_FILE)

# Read the .env file manually (dotenv may not parse our 2-line format correctly)
with open(ENV_FILE, "r") as f:
    env_lines = [line.strip() for line in f if line.strip() and not line.startswith("#")]

# Line 1: Databricks workspace URL (with /?o=... workspace ID)
# Line 2: PAT token
_raw_databricks_url = env_lines[0] if len(env_lines) > 0 else ""
DATABRICKS_TOKEN = env_lines[1] if len(env_lines) > 1 else os.getenv("DATABRICKS_TOKEN", "")

# Parse the Databricks URL
if "?" in _raw_databricks_url:
    DATABRICKS_HOST = _raw_databricks_url.split("?")[0].rstrip("/")
    DATABRICKS_WORKSPACE_ID = _raw_databricks_url.split("o=")[-1] if "o=" in _raw_databricks_url else ""
else:
    DATABRICKS_HOST = _raw_databricks_url.rstrip("/")
    DATABRICKS_WORKSPACE_ID = ""

# ---------------------------------------------------------------------------
# Execution Mode Detection
# ---------------------------------------------------------------------------
IS_DATABRICKS = "DATABRICKS_RUNTIME_VERSION" in os.environ
IS_LOCAL = not IS_DATABRICKS
RUN_MODE: Literal["local", "databricks"] = "databricks" if IS_DATABRICKS else "local"

# ---------------------------------------------------------------------------
# Project Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DOCS_DIR = PROJECT_ROOT / "docs"
DOWNLOADED_DOCS_DIR = DOCS_DIR / "downloaded"
BRONZE_DIR = DATA_DIR / "bronze"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"
SEMANTIC_DIR = DATA_DIR / "semantic"

# ---------------------------------------------------------------------------
# Databricks Configuration (used when RUN_MODE == "databricks")
# ---------------------------------------------------------------------------
@dataclass
class DatabricksConfig:
    """Connection and workspace configuration for Databricks."""
    host: str = DATABRICKS_HOST
    token: str = DATABRICKS_TOKEN
    workspace_id: str = DATABRICKS_WORKSPACE_ID
    http_path: str = f"/sql/1.0/warehouses/{os.getenv('DATABRICKS_WAREHOUSE_ID', '')}"  # set if using SQL warehouse

    @property
    def is_configured(self) -> bool:
        return bool(self.host and self.token)

    @property
    def unity_catalog_name(self) -> str:
        """Default UC catalog for the Semantic Medallion."""
        return "semantic_medallion"

# ---------------------------------------------------------------------------
# FEMA OpenFEMA API Configuration
# ---------------------------------------------------------------------------
@dataclass
class FemaAPIConfig:
    """Configuration for FEMA OpenFEMA data ingestion."""
    base_url: str = "https://www.fema.gov/api/open"

    # Dataset endpoints
    datasets: Dict[str, str] = field(default_factory=lambda: {
        "claims":       "/v2/FimaNfipClaims",
        "policies":     "/v2/FimaNfipPolicies",
        "multi_loss":   "/v1/NfipMultipleLossProperties",
        "communities":  "/v1/NfipCommunityStatusBook",
    })

    # Pagination
    page_size: int = 1000  # $top parameter
    max_retries: int = 5
    backoff_factor: float = 2.0  # Exponential backoff multiplier
    timeout_seconds: int = 120

# ---------------------------------------------------------------------------
# Delta Lake / Spark Configuration
# ---------------------------------------------------------------------------
@dataclass
class SparkConfig:
    """Spark session configuration for Delta Lake operations.

    Target: DBR 17.3 LTS (Spark 4.0.0) — current LTS as of June 2026.
    Also compatible with DBR 18 Beta (Spark 4.1.0).
    """
    app_name: str = "SemanticMedallionArchitecture"
    master: str = "local[*]"  # local mode; Databricks overrides this

    # DBR version (for reference — actual version set in databricks.yml)
    dbr_version: str = "17.3"       # LTS, supported through Oct 2028
    spark_version: str = "4.0.0"    # Apache Spark bundled with DBR 17.3

    # Delta Lake settings
    delta_checkpoint_interval: int = 10
    delta_auto_optimize: bool = True
    delta_auto_compact: bool = True

    # Shuffle partitions (tune based on data size)
    shuffle_partitions: int = 8

# ---------------------------------------------------------------------------
# Catalog / Schema Names (Unity Catalog convention)
# ---------------------------------------------------------------------------
@dataclass
class CatalogConfig:
    """Unity Catalog schema organization.

    Following Databricks best practices: separate catalogs per layer,
    schemas per domain within each catalog.
    """
    catalog_name: str = "semantic_medallion"

    # Layer schemas
    bronze_schema: str = "bronze"
    silver_schema: str = "silver"
    gold_schema: str = "gold"
    semantic_schema: str = "semantic"

    # Table naming convention: {catalog}.{schema}.{table_name}
    @property
    def bronze_prefix(self) -> str:
        return f"{self.catalog_name}.{self.bronze_schema}"

    @property
    def silver_prefix(self) -> str:
        return f"{self.catalog_name}.{self.silver_schema}"

    @property
    def gold_prefix(self) -> str:
        return f"{self.catalog_name}.{self.gold_schema}"

    @property
    def semantic_prefix(self) -> str:
        return f"{self.catalog_name}.{self.semantic_schema}"

# ---------------------------------------------------------------------------
# IRI Namespace Configuration (W3C Semantic Web Standards)
# ---------------------------------------------------------------------------
@dataclass
class IRIConfig:
    """IRI (Internationalized Resource Identifier) namespaces.

    Following W3C Linked Data principles, every semantic entity in our
    architecture is identified by a globally unique IRI. This ensures:
      - Unambiguous machine-readable identification
      - Interoperability with enterprise knowledge graphs
      - RDF-compliant metadata that can be queried via SPARQL

    Namespace structure:
      sm:   Semantic Medallion core vocabulary
      sm-g: Glossary entries
      sm-m: Metric definitions
      sm-r: Entity relationships
      sm-d: Gold-layer data products (DCAT datasets)
      sm-c: Code lists / controlled vocabularies (SKOS)
    """
    base: str = "https://semanticmedallion.dev/ns#"

    # Sub-namespaces
    glossary: str = "https://semanticmedallion.dev/glossary/"
    metrics: str = "https://semanticmedallion.dev/metrics/"
    relationships: str = "https://semanticmedallion.dev/relationships/"
    datasets: str = "https://semanticmedallion.dev/datasets/"
    codes: str = "https://semanticmedallion.dev/codes/"
    templates: str = "https://semanticmedallion.dev/ottr/"

    # Standard external namespaces used
    dcat: str = "http://www.w3.org/ns/dcat#"
    dct: str = "http://purl.org/dc/terms/"
    skos: str = "http://www.w3.org/2004/02/skos/core#"
    rdf: str = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
    rdfs: str = "http://www.w3.org/2000/01/rdf-schema#"
    owl: str = "http://www.w3.org/2002/07/owl#"
    xsd: str = "http://www.w3.org/2001/XMLSchema#"
    prov: str = "http://www.w3.org/ns/prov#"
    foaf: str = "http://xmlns.com/foaf/0.1/"
    schema_org: str = "https://schema.org/"

# ---------------------------------------------------------------------------
# maplib / Semantic Knowledge Space Configuration
# ---------------------------------------------------------------------------
@dataclass
class MaplibConfig:
    """Configuration for the maplib RDF knowledge graph engine.

    maplib is a Rust-backed, Apache Arrow-native RDF engine that maps
    DataFrames→RDF via OTTR templates. It bundles SPARQL, SHACL, and
    Turtle/JSON-LD serialization into a single compact library.

    Features:
      - OTTR template expansion (DataFrame → RDF triples)
      - Built-in SPARQL engine (Oxigraph/Rust, 47-182× faster than alternatives)
      - Native Parquet export (for Unity Catalog Volumes)
      - Automatic SHACL validation (enterprise tier)
    """
    # OTTR template configuration
    template_count: int = 5  # Number of standard OTTR templates

    # Export formats
    export_formats: List[str] = field(default_factory=lambda: [
        "turtle", "json-ld", "ntriples", "parquet",
    ])

    # SPARQL query defaults
    sparql_max_rows: int = 10000

    # SHACL validation (enterprise tier via pyshacl)
    shacl_enabled: bool = True

    # Auto-generated namespace
    namespace_base: str = "https://semanticmedallion.dev/"


# ---------------------------------------------------------------------------
# Databricks Agent Configuration (Mosaic AI Agent Framework GA)
# ---------------------------------------------------------------------------
@dataclass
class AgentConfig:
    """Configuration for the Mosaic AI Agent (GA as of early 2026).

    The Semantic Medallion Agent bridges natural language to the
    Semantic Knowledge Space (SKS) and Gold layer tables.

    It uses Managed MCP tools (UC Functions) to:
      - Look up business glossary terms
      - Retrieve KPI formulas (SQL)
      - Resolve coded values
      - Find join paths between tables

    2026 features:
      - Managed MCP — governed tool surface via Unity Catalog
      - Lakebase — persistent agent memory (Delta-backed)
      - AI Gateway — single control plane for all model/tool calls
      - MLflow 3 Tracing — GenAI-native observability
      - CLEARS Eval — standardized 6-dimension quality rubric
    """
    agent_name: str = "semantic_medallion_agent"
    model: str = "databricks-claude-sonnet-4-6"
    temperature: float = 0.1
    max_tokens: int = 4096
    max_iterations: int = 10

    # Tool access (exposed as Managed MCP tools via UC)
    enabled_tools: List[str] = field(default_factory=lambda: [
        # Query tools (read-only)
        "lookup_glossary",
        "get_metric_formula",
        "resolve_code",
        "find_join_path",
        "list_datasets",
        "validate_sql_against_semantics",
        "get_semantic_context",
        # Gold generation tools (write capability)
        "generate_gold_table",
        "list_metrics_available",
        "list_silver_schemas",
        "find_gold_config",
        "deploy_gold_table",
    ])

    # Lakebase persistent memory (new in 2026)
    lakebase_enabled: bool = True

    # AI Gateway integration
    ai_gateway_enabled: bool = True

    # MLflow 3 evaluation (CLEARS)
    evaluation_enabled: bool = True

    # SQL Warehouse for query execution
    sql_warehouse_id: Optional[str] = None


# ---------------------------------------------------------------------------
# AI / LLM Configuration (June 2026 — latest models via AI Gateway)
# ---------------------------------------------------------------------------
@dataclass
class AIConfig:
    """Configuration for the AI Query Interface and AI Gateway.

    As of June 2026, Databricks hosts these foundation models natively
    via the AI Gateway. Use the fully-qualified model endpoint name.
    """
    # Primary model for SQL generation (Claude Sonnet 4.6 — latest June 2026)
    model: str = "databricks-claude-sonnet-4-6"

    # Alternative models available in the workspace
    alt_models: List[str] = field(default_factory=lambda: [
        "databricks-claude-opus-4-8",     # Highest capability, complex reasoning
        "databricks-gpt-5-4",             # Strong SQL generation
        "databricks-gemini-3-1-pro",      # Multimodal, long context
        "databricks-llama-4-maverick",    # Open-source option
    ])

    max_context_tokens: int = 8000     # Max tokens for semantic context injection
    temperature: float = 0.0           # Deterministic SQL generation
    max_retries: int = 3

    # AI Gateway configuration (control plane for all model calls)
    ai_gateway_enabled: bool = True
    ai_gateway_rate_limit_per_minute: int = 100

    # Pre-built report templates (guaranteed accuracy queries)
    report_template_count: int = 20

# ---------------------------------------------------------------------------
# Business Domain Configuration
# ---------------------------------------------------------------------------
@dataclass
class BusinessConfig:
    """Insurance domain-specific configuration."""
    firm_name: str = "Insurance Analytics Firm"
    primary_line: str = "Flood Insurance"

    # NFIP program start date (earliest valid date)
    nfip_program_start: str = "1978-01-01"

    # CRS (Community Rating System) discount tiers
    # Class → (SFHA discount %, Non-SFHA discount %)
    crs_discount_tiers: Dict[int, tuple] = field(default_factory=lambda: {
        1:  (45, 10), 2:  (40, 10), 3:  (35, 10), 4:  (30, 10),
        5:  (25, 10), 6:  (20, 10), 7:  (15, 5),  8:  (10, 5),
        9:  (5,  5),  10: (0,  0),
    })

    # Flood zone risk hierarchy (for risk scoring)
    # Higher score = higher risk
    flood_zone_risk_scores: Dict[str, int] = field(default_factory=lambda: {
        "VE": 100, "V": 100, "V1": 100, "V2": 100, "V30": 100,
        "AE": 80,  "A": 80,  "A1": 80,  "A30": 80,
        "AH": 70,  "AO": 70, "A99": 50,
        "AR": 40,  "AR/AE": 40, "AR/AH": 40, "AR/AO": 40,
        "D": 20,   "X": 10,  "B": 10,  "C": 10,
    })

    # Building occupancy risk weights (for risk scoring)
    occupancy_risk_weights: Dict[int, float] = field(default_factory=lambda: {
        1: 0.8,   # Single family
        2: 1.0,   # 2-4 units
        3: 1.2,   # 5+ units
        4: 1.5,   # Non-residential
        6: 1.3,   # Non-res business
    })

# ---------------------------------------------------------------------------
# Global Configuration Singleton
# ---------------------------------------------------------------------------
@dataclass
class GlobalConfig:
    """Aggregated configuration — single access point for all settings."""
    databricks: DatabricksConfig = field(default_factory=DatabricksConfig)
    fema: FemaAPIConfig = field(default_factory=FemaAPIConfig)
    spark: SparkConfig = field(default_factory=SparkConfig)
    catalog: CatalogConfig = field(default_factory=CatalogConfig)
    iri: IRIConfig = field(default_factory=IRIConfig)
    maplib: MaplibConfig = field(default_factory=MaplibConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    ai: AIConfig = field(default_factory=AIConfig)
    business: BusinessConfig = field(default_factory=BusinessConfig)
    run_mode: str = RUN_MODE

    # Paths (set at module level, exposed here for convenience)
    @property
    def DATA_DIR(self) -> Path:
        return PROJECT_ROOT / "data"
    @property
    def BRONZE_DIR(self) -> Path:
        return self.DATA_DIR / "bronze"
    @property
    def SILVER_DIR(self) -> Path:
        return self.DATA_DIR / "silver"
    @property
    def GOLD_DIR(self) -> Path:
        return self.DATA_DIR / "gold"
    @property
    def SEMANTIC_DIR(self) -> Path:
        return self.DATA_DIR / "semantic"
    @property
    def DOCS_DIR(self) -> Path:
        return PROJECT_ROOT / "docs"

    def __post_init__(self):
        """Validate configuration on initialization."""
        if self.run_mode == "databricks" and not self.databricks.is_configured:
            raise ValueError(
                "Databricks mode requires DATABRICKS_HOST and DATABRICKS_TOKEN. "
                "Ensure .env file is configured correctly."
            )


# Singleton instance — import this everywhere
config = GlobalConfig()

# ---------------------------------------------------------------------------
# Convenience exports
# ---------------------------------------------------------------------------
__all__ = [
    "config",
    "DatabricksConfig", "FemaAPIConfig", "SparkConfig",
    "CatalogConfig", "IRIConfig", "MaplibConfig", "AgentConfig",
    "AIConfig", "BusinessConfig",
    "DATABRICKS_HOST", "DATABRICKS_TOKEN", "IS_DATABRICKS", "IS_LOCAL",
]

# Print config summary on import (helpful for debugging)
if __name__ == "__main__":
    print(f"Run Mode:     {RUN_MODE}")
    print(f"Databricks:   {DATABRICKS_HOST} (configured: {config.databricks.is_configured})")
    print(f"FEMA API:     {config.fema.base_url}")
    print(f"IRI Base:     {config.iri.base}")
    print(f"AI Model:     {config.ai.model}")
