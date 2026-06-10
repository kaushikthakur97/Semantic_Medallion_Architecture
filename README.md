# 🏛️ Semantic Medallion Architecture

**Production-ready, Databricks-native, W3C Semantic Web framework for data lakehouses.**

[![Tests](https://img.shields.io/badge/tests-93%20passed-brightgreen)](tests/)
[![Python](https://img.shields.io/badge/python-3.10+-blue)](https://python.org)
[![Databricks](https://img.shields.io/badge/databricks-native-orange)](https://databricks.com)
[![W3C](https://img.shields.io/badge/W3C-standards-blueviolet)](https://www.w3.org/standards/semanticweb/)

---

## What Is This?

The **Semantic Medallion Architecture** extends Databricks' classic Bronze→Silver→Gold medallion pattern with a **Semantic Knowledge Space (SKS)** — a W3C-compliant RDF knowledge graph layer that bridges business language to data. Instead of data engineers translating "what was our loss ratio in Florida last quarter?" into SQL every time, the SKS teaches an AI agent what business terms mean, which tables contain what data, and how KPIs are calculated.

**In one sentence**: A production-ready framework that makes data lakehouses semantically self-describing, AI-queryable, and sellable to any business domain.

### Core Innovation: The Semantic Knowledge Space (SKS)

| Traditional Medallion | Semantic Medallion |
|---|---|
| Bronze → Silver → Gold | Bronze → Silver → Gold → **SKS ↔ AI Agent** |
| Data only | Data + Business Meaning (RDF Knowledge Graph) |
| Human-written SQL | AI Agent uses SKS to write correct SQL automatically |
| Column names are strings | Column names are SKOS Concepts with definitions |
| No formal metric catalog | KPIs are `sm:Metric` instances with SQL formulas |
| Tables are silos | Tables are `dcat:Dataset` entities with join paths |
| Coded values (A, 1, VE) are opaque | Codes are SKOS Concepts with business meanings |

---

## Architecture Diagram

```
┌──────────────────────────────────────────────────────────────┐
│                      USER INTERFACE                           │
│  Natural Language: "What's the loss ratio in Florida?"        │
└────────────────────┬─────────────────────────────────────────┘
                     │
┌────────────────────▼─────────────────────────────────────────┐
│               AI AGENT (Mosaic AI Agent Framework GA)         │
│  Tools: lookup_glossary(), get_metric_formula(),              │
│         resolve_code(), find_join_path(), list_datasets()     │
│  Managed MCP + AI Gateway + Lakebase memory                  │
│  Flow: Question → Glossary Lookup → Formula Retrieval        │
│        → SQL Generation → Validation → DBSQL Execution       │
└────────────────────┬─────────────────────────────────────────┘
                     │ Managed MCP tools (Unity Catalog governed)
┌────────────────────▼─────────────────────────────────────────┐
│           SEMANTIC KNOWLEDGE SPACE (SKS)                       │
│  Unity Catalog Schema: semantic_medallion.semantic             │
│  ┌──────────────────────────────────────────────────────┐    │
│  │ RDF Knowledge Graph (maplib + Polars + Apache Arrow)  │    │
│  │ • Glossary Concepts (SKOS) — 15+ business terms      │    │
│  │ • Metric Definitions (sm:Metric) — 10 KPIs with SQL  │    │
│  │ • Dataset Catalog (DCAT) — 10 Gold tables described  │    │
│  │ • Code Schemes (SKOS ConceptScheme) — domain codes    │    │
│  │ • Entity Relationships (sm:Relationship) — join paths│    │
│  │ • SPARQL Engine — 30+ pre-built queries              │    │
│  └──────────────────────────────────────────────────────┘    │
└────────────────────┬─────────────────────────────────────────┘
                     │ reads/writes via Lakeflow Declarative Pipelines
┌────────────────────▼─────────────────────────────────────────┐
│                  GOLD LAYER (10 Tables)                        │
│  Unity Catalog: semantic_medallion.gold.*                      │
│  Aggregated KPIs: Loss Ratio, Claims Frequency,                │
│  Risk Scores, Premium Adequacy, Policy Penetration            │
│  Auto-compacted, Change Data Feed enabled                     │
└────────────────────┬─────────────────────────────────────────┘
                     │
┌────────────────────▼─────────────────────────────────────────┐
│              SILVER LAYER (Validated + Quarantine)             │
│  Unity Catalog: semantic_medallion.silver.*                    │
│  Domain-validated, type-cast, deduplicated                    │
└────────────────────┬─────────────────────────────────────────┘
                     │
┌────────────────────▼─────────────────────────────────────────┐
│              BRONZE LAYER (Immutable Raw Data)                 │
│  Unity Catalog: semantic_medallion.bronze.*                    │
│  Append-only, partitioned by state, CDC enabled               │
│  Source: FEMA OpenFEMA API (NFIP Claims, Policies, etc.)     │
└──────────────────────────────────────────────────────────────┘
```

---

## Technology Stack

### Core Libraries

| Library | What It Does | Why We Chose It |
|---|---|---|
| **[maplib](https://pypi.org/project/maplib/)** | RDF knowledge graph engine (Rust) | All-in-one: OTTR templates, SPARQL, SHACL, Turtle/JSON-LD/Parquet export. 47-182× faster than alternatives. One compact library instead of 5+ (rdflib, SPARQLWrapper, OWL-RL, etc.) |
| **[Polars](https://pola.rs/)** | DataFrame library (Rust) | maplib's native DataFrame engine. Faster than Pandas, Arrow-native. |
| **[PySpark](https://spark.apache.org/docs/latest/api/python/)** | Distributed data processing (Spark 4.0+) | Native Databricks engine for Delta Lake operations |
| **[Delta Lake](https://delta.io/)** | ACID storage layer | Foundation of the medallion pattern — time travel, schema enforcement, auto-compaction |
| **[pyshacl](https://github.com/RDFLib/pySHACL)** | SHACL validation | Validates RDF graph quality (complements maplib's enterprise SHACL) |
| **[MLflow 3](https://mlflow.org/)** | GenAI-native lifecycle & tracing | Agent evaluation (CLEARS), tracing, model registry |

### Databricks-Native Features (June 2026)

| Feature | What It Does | Where Used |
|---|---|---|
| **Unity Catalog** | Data + AI governance | All tables in `semantic_medallion.{bronze,silver,gold,semantic}` |
| **Lakeflow Spark Declarative Pipelines** | Declarative ETL pipelines (formerly DLT) | Bronze→Silver→Gold with auto-dependency resolution |
| **Databricks Workflows** | Orchestration DAG | 8-task pipeline with error handling and retries |
| **AI Gateway** | Single control plane for model/tool calls | Routing, rate limiting, PII detection, guardrails |
| **Managed MCP** | Model Context Protocol — governed tool surface | Agent tools exposed via UC permissions |
| **Mosaic AI Agent Framework** | Production AI agent authoring & deployment | `databricks.agents.deploy()` — single-call deploy |
| **Lakebase** | Persistent agent memory (Delta-backed) | Conversation history, workflow state in the lakehouse |
| **Declarative Automation Bundles** | Infrastructure-as-code (formerly DAB) | `databricks bundle deploy` — single command deployment |
| **MLflow 3 Tracing** | GenAI-native observability | Cross-platform agent tracing, CLEARS evaluation |
| **Auto-Compaction** | Automatic small file merging | All Delta tables with `delta.autoOptimize.autoCompact` |
| **Change Data Feed (CDC)** | Row-level change tracking | All tables with `delta.enableChangeDataFeed` |

---

## Abbreviations & Glossary

### W3C Semantic Web Standards

| Abbreviation | Full Name | What It Means |
|---|---|---|
| **RDF** | Resource Description Framework | W3C standard for representing data as subject→predicate→object triples. Like "LossRatio → is_a → Metric". |
| **SKOS** | Simple Knowledge Organization System | W3C standard for taxonomies and glossaries. Defines Concepts, ConceptSchemes, and relationships (broader/narrower). |
| **DCAT** | Data Catalog Vocabulary | W3C standard for describing datasets. Each Gold table is a `dcat:Dataset` with title, description, and table name. |
| **OTTR** | Reasonable Ontology Templates | W3C standard for mapping tabular data to RDF. Defines templates with parameters that expand into RDF triples. |
| **SHACL** | Shapes Constraint Language | W3C standard for validating RDF graph quality. "Every Concept must have a label" is a SHACL shape. |
| **OWL** | Web Ontology Language | W3C standard for formal ontologies with inference. "If X is_a FloodZone then X is_a GeographicRegion." |
| **SPARQL** | SPARQL Protocol and RDF Query Language | SQL for RDF graphs. `SELECT ?concept WHERE { ?concept a skos:Concept }` finds all business terms. |
| **IRI** | Internationalized Resource Identifier | Globally unique IDs for semantic entities. e.g., `https://semanticmedallion.dev/glossary/LossRatio`. |

### Insurance Domain Terms

| Term | Definition |
|---|---|
| **NFIP** | National Flood Insurance Program — FEMA-managed flood insurance for US properties |
| **FEMA** | Federal Emergency Management Agency — provides NFIP data via OpenFEMA API |
| **Loss Ratio** | Claims paid ÷ Premiums earned × 100. Above 100% = underwriting loss |
| **Claims Frequency** | Number of claims per policy in force. How often insured events happen |
| **Average Severity** | Average dollar amount paid per claim. How bad the damage is |
| **Repetitive Loss Property (RLP)** | Property with 2+ claims of $1,000+ each within 10 years |
| **Severe Repetitive Loss (SRL)** | Property with 4+ claims of $5,000+ totaling $20,000+, or 2+ claims exceeding property value |
| **CRS** | Community Rating System — FEMA program rating communities 1-10 for floodplain management. Class 1 = best (45% premium discount) |
| **SFHA** | Special Flood Hazard Area — FEMA-designated high-risk flood zones (A and V zones) |
| **Premium Adequacy** | How well premiums cover expected losses. Ratio > 1.0 = rates are adequate |
| **Policy Penetration** | Percentage of eligible properties that carry flood insurance |

### Databricks Terms (June 2026)

| Term | Definition |
|---|---|
| **Medallion Architecture** | Data organization: Bronze (raw), Silver (validated), Gold (aggregated). Extended here with Semantic Knowledge Space |
| **Unity Catalog (UC)** | Databricks' governance platform — manages catalogs, schemas, tables, volumes, functions, and permissions |
| **Lakeflow Spark Declarative Pipelines** | Declarative pipeline framework (formerly Delta Live Tables / DLT). API: `from pyspark import pipelines as dp` with `@dp.materialized_view()` |
| **Declarative Automation Bundle** | Infrastructure-as-code (formerly Asset Bundles / DAB) — define all resources in YAML, deploy with `databricks bundle deploy` |
| **AI Gateway** | Single control plane for all model and tool calls — routing, rate limiting, PII detection, guardrails, usage tracking |
| **Managed MCP** | Model Context Protocol — governed tool exposure via Unity Catalog. Agent inherits user's UC permissions automatically |
| **Mosaic AI Agent Framework** | Production AI agent platform — `databricks.agents.deploy()` deploys to Model Serving with one call |
| **Lakebase** | Persistent agent memory stored in Delta tables — conversation history and workflow state in the lakehouse |
| **MLflow 3** | GenAI-native lifecycle management — agent tracing, CLEARS evaluation, model registry |
| **CLEARS** | Standardized 6-dimension evaluation: Correctness, Latency, Execution, Adherence, Relevance, Safety |
| **Change Data Feed (CDC)** | Tracks every row-level change in a Delta table for incremental processing |
| **Auto-Compaction** | Automatically merges small Delta files into larger ones for query performance |

---

## Project Structure

```
Semantic_Medallion_Architecture/
│
├── .env                                    # Databricks credentials (workspace URL + PAT)
├── databricks.yml                          # Declarative Automation Bundle — deploy with `databricks bundle deploy`
├── requirements.txt                        # Python dependencies (maplib, pyspark 4.0+, polars, etc.)
├── README.md                               # You are here
│
├── config/                                 # CONFIGURATION (single source of truth)
│   ├── settings.py                         # All configs: Databricks, FEMA, Spark 4.0, IRIs, maplib, AI Agent
│   └── code_mappings.py                    # SME-authored: Flood zone codes -> meanings, CRS classes, etc.
│
├── semantic/                               # SEMANTIC KNOWLEDGE SPACE (maplib-powered)
│   ├── maplib_engine.py                    # Core RDF engine (Model, Template, SPARQL, export)
│   ├── knowledge_graph_builder.py          # Builds complete RDF graph from code mappings + metrics
│   ├── sparql_queries.py                   # 30+ pre-built SPARQL queries for common lookups
│   └── shacl_shapes.py                     # SHACL validation shapes (pyshacl)
│
├── gold/                                   # GOLD LAYER (real Spark 4.0 aggregations)
│   ├── risk_scoring_engine.py              # Composite risk scoring (0-100) with weighted factors
│   └── dlt_gold_pipeline.py                # Lakeflow DP pipeline (dp API) — all 10 Gold tables
│
├── ai_interface/                           # AI INTERFACE LAYER (Mosaic AI Agent Framework)
│   ├── databricks_agent.py                 # Mosaic AI Agent (Managed MCP + Lakebase + AI Gateway)
│   ├── agent_tools.py                      # 8 Managed MCP tools (Unity Catalog Functions)
│   └── query_engine.py                     # NL->SQL engine (Anthropic API + semantic context)
│
├── bronze/                                 # BRONZE LAYER
│   └── fema_api_client.py                  # FEMA OpenFEMA API client (pagination, dedup)
│
├── silver/                                 # SILVER LAYER
│   └── quality_engine.py                   # Type casting, domain validation, deduplication
│
├── spark/                                  # SPARK INFRASTRUCTURE
│   └── spark_manager.py                    # Delta Lake session manager, Unity Catalog init
│
├── orchestration/                          # PIPELINE ORCHESTRATION
│   └── pipeline_runner.py                  # End-to-end pipeline runner with checkpointing
│
├── databricks/                             # DATABRICKS DEPLOYABLES
│   ├── notebooks/                          # Notebooks for each pipeline stage
│   │   └── 00_setup_unity_catalog.py       # Creates UC catalog, schemas, Delta tables
│   └── workflows/                          # Workflow JSON definitions
│
├── tests/                                  # COMPREHENSIVE TEST SUITE (93 tests, 100% pass)
│   ├── test_semantic_maplib.py             # Core engine: templates, mapping, SPARQL, export
│   ├── test_semantic_sparql.py             # 30+ SPARQL queries: glossary, metrics, codes
│   └── test_agent_tools.py                 8 agent tools: glossary, metrics, codes, joins
│
└── data/                                   # Local data storage (for development mode)
```

---

## How It Works — End to End

### Step 1: Bronze — Ingest Raw Data

```python
# FEMA data is ingested from the OpenFEMA API into Delta tables
from bronze.fema_api_client import FemaAPIClient

client = FemaAPIClient()
client.ingest_all_datasets()  # Claims, Policies, Multi-Loss Properties, Communities
```

**What happens**: Data flows from FEMA's API into `semantic_medallion.bronze.*` Delta tables. Partitioned by state. Append-only. Change Data Feed enabled. Metadata drift is checked before ingestion.

**Tables**: `bronze_nfip_claims`, `bronze_nfip_policies`

---

### Step 2: Silver — Clean & Validate

```python
# Domain validation against SME-authored code mappings
from silver.quality_engine import SilverQualityPipeline

pipeline = SilverQualityPipeline()
pipeline.process_batch(claims_df, policies_df)
```

**What happens**: Columns are type-cast (strings to decimals, dates). Coded values are validated against `config/code_mappings.py` (e.g., is `occupancyType=1` valid?). Records that fail go to `_quarantine` tables. Duplicates are removed.

**Tables**: `silver_claims`, `silver_policies`, `silver_claims_quarantine`, etc.

---

### Step 3: Gold — Compute KPIs

```sql
-- Example: Loss Ratio by State (from gold_loss_ratio_analysis)
SELECT
    state,
    SUM(total_claims_paid) / NULLIF(SUM(total_premiums), 0) * 100 AS loss_ratio_pct
FROM semantic_medallion.gold.gold_loss_ratio_analysis
GROUP BY state
ORDER BY loss_ratio_pct DESC;
```

**What happens**: The Lakeflow Declarative Pipeline in `gold/dlt_gold_pipeline.py` (using `@dp.materialized_view()`) computes all 10 Gold tables from Silver data using Spark SQL aggregations with window functions, percentiles, and multi-table joins. All tables have auto-compaction and CDC enabled. Built on Spark 4.0+ (DBR 17.3 LTS).

**10 Gold Tables**:

| Table | What It Contains | KPI |
|---|---|---|
| `gold_claim_summary` | Aggregated claims by time, geography, zone | Claims count, total paid |
| `gold_flood_risk_by_zone` | Risk metrics by FEMA flood zone | Claim frequency, avg severity |
| `gold_loss_ratio_analysis` | Claims paid vs premiums by segment | **Loss Ratio** |
| `gold_repetitive_loss_hotspots` | RLP/SRL property clusters | **Repetitive Loss Ratio** |
| `gold_community_risk_index` | Composite risk per community | **Community Risk Index** (0-100) |
| `gold_severity_trends` | Claims severity over time | **YoY Severity Change** |
| `gold_building_risk_profile` | Risk by building type | Risk by occupancy/basement/floors |
| `gold_policy_penetration` | Coverage gaps by geography | **Policy Penetration Rate** |
| `gold_premium_adequacy` | Premium vs claims paid | **Premium Adequacy Ratio** |
| `gold_risk_scoring` | Per-property risk scores | **Composite Risk Score** (0-100) |

---

### Step 4: Semantic Knowledge Space — Build the RDF Graph

```python
from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

builder = KnowledgeGraphBuilder()
stats = builder.build_all()  # Builds complete RDF graph from:
                             # 1. Code mappings (SKOS ConceptSchemes)
                             # 2. Metric definitions (with SQL formulas)
                             # 3. DCAT dataset catalog
                             # 4. Business glossary
                             # 5. Entity relationships (join paths)

# Validate
validation = builder.validate()
print(f"Valid: {validation['is_valid']}")
print(f"Total triples: {builder.sks.size}")

# Export to all formats
builder.export_all("./knowledge_graph/")
# Creates: semantic_knowledge_graph.ttl, .jsonld, .nt, .parquet/
```

**What happens**: maplib's OTTR template engine maps DataFrames -> RDF triples. The resulting knowledge graph contains:
- **195+ triples** describing the entire data landscape
- **SKOS Concepts**: 15+ business glossary terms with definitions
- **sm:Metric instances**: 10 KPIs with executable SQL formulas
- **dcat:Dataset entries**: All 10 Gold tables with descriptions
- **sm:Relationship entries**: 8+ join paths with cardinalities
- **Code concepts**: Resolvable from `config/code_mappings.py`

**OTTR Template example** (GlossaryEntry):

```turtle
# Template definition (auto-generated by maplib)
p0:GlossaryEntry [
    ottr:IRI ?glossary_iri,
    ?pref_label,
    ?definition,
    ?concept_scheme
] :: {
    ottr:Triple(?glossary_iri, rdf:type, skos:Concept),
    ottr:Triple(?glossary_iri, skos:prefLabel, ?pref_label),
    ottr:Triple(?glossary_iri, skos:definition, ?definition),
    ottr:Triple(?glossary_iri, skos:inScheme, ?concept_scheme)
} .
```

**SPARQL query example**:

```sparql
# Find all metrics with their SQL formulas
PREFIX sm: <https://semanticmedallion.dev/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

SELECT ?label ?formula WHERE {
    ?metric a sm:Metric ;
        skos:prefLabel ?label ;
        sm:formula ?formula .
}
```

Returns:
```
Loss Ratio          | SUM(claims_paid) / NULLIF(SUM(premiums), 0) * 100
Claims Frequency    | COUNT(DISTINCT claim_id) / NULLIF(COUNT(DISTINCT policy_id), 0)
Composite Risk Score| 0.40*flood_zone + 0.30*elevation + 0.20*loss_history + 0.10*mitigation
...
```

---

### Step 5: AI Agent — Natural Language Querying (Mosaic AI Agent Framework GA)

```python
# User asks: "What was the loss ratio in Florida for 2024?"
# The Mosaic AI Agent uses Managed MCP tools automatically:

# Tool 1: Understand the question
result = lookup_glossary("Loss Ratio")
# -> "Ratio of claims paid to premiums earned x 100"

# Tool 2: Get the SQL formula
result = get_metric_formula("Loss Ratio")
# -> "SUM(claims_paid) / NULLIF(SUM(premiums), 0) * 100"

# Tool 3: Find the right table
result = list_datasets()
# -> "gold_loss_ratio_analysis: Loss ratio (claims paid / coverage) by segment"

# Tool 4: Resolve "Florida" to state code
result = resolve_code("US_STATE_CODES", "Florida")
# -> "FL"

# Tool 5: Validate the generated SQL
result = validate_sql_against_semantics("""
    SELECT state, SUM(claims_paid)/NULLIF(SUM(premiums),0)*100 AS loss_ratio
    FROM semantic_medallion.gold.gold_loss_ratio_analysis
    WHERE state = 'FL'
""")
# -> "Valid: 2 tables found, 1 metric detected"

# Agent executes SQL via DBSQL Managed MCP tool and returns:
# "Florida's loss ratio for 2024 was 78.3%, indicating profitable underwriting."

# Deploy the agent to Model Serving (single command):
from ai_interface.databricks_agent import deploy_agent
deployment = deploy_agent()
print(f"Agent endpoint: {deployment.query_endpoint}")
```

**8 Agent Tools**:

| Tool | What It Does | Example Output |
|---|---|---|
| `lookup_glossary(term)` | Find business definitions | "Loss Ratio: Claims paid / Premiums x 100" |
| `get_metric_formula(name)` | Get SQL formula for a KPI | `SUM(claims) / NULLIF(SUM(premiums), 0) * 100` |
| `resolve_code(field, value)` | Decode a coded field | "VE -> High-risk coastal flood zone" |
| `find_join_path(table_a, table_b)` | Find how to join two tables | "Join on: policy_id, Cardinality: 1:N" |
| `list_datasets()` | List all Gold tables | 10 tables with descriptions |
| `query_semantic_graph(sparql)` | Explore the RDF graph | SPARQL results as JSON |
| `validate_sql_against_semantics(sql)` | Check SQL correctness | "2 tables referenced, 1 metric detected" |
| `get_semantic_context()` | Full semantic landscape | All tables, metrics, relationships |

---

## Deployment

### One-Command Deploy

```bash
# 1. Clone and configure
git clone <repo>
cd Semantic_Medallion_Architecture

# 2. Set your Databricks credentials in .env
echo "https://your-workspace.cloud.databricks.com" > .env
echo "dapi_your_pat_token_here" >> .env

# 3. Install dependencies
pip install -r requirements.txt

# 4. Deploy to Databricks workspace
databricks bundle deploy

# 5. Run the pipeline
databricks bundle run semantic_medallion_pipeline
```

### What Gets Deployed

| Resource | Purpose |
|---|---|
| Unity Catalog `semantic_medallion` | Data + AI governance catalog |
| Schemas: `bronze`, `silver`, `gold`, `semantic` | Medallion layer isolation |
| Unity Catalog Volume: `semantic_graphs` | RDF knowledge graph storage (Turtle, Parquet) |
| Lakeflow DP Pipeline | Bronze→Silver→Gold automation (was DLT) |
| Workflow (8 tasks) | End-to-end orchestration with retries |
| Model Serving Endpoint | Mosaic AI Agent with 8 Managed MCP tools |
| Quality Monitors | Lakehouse Monitoring on Gold tables |
| Notebooks | Interactive exploration |

### Pipeline Schedule

The workflow runs on a **monthly schedule** (0:00 on the 1st, America/New_York timezone), matching FEMA's data refresh cadence. Ad-hoc runs can be triggered via `databricks bundle run`.

---

## Code Examples

### Build the Knowledge Graph Locally

```python
from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

builder = KnowledgeGraphBuilder()
stats = builder.build_all()

print(f"Graph: {stats['total_triples']} triples")
print(f"Glossary: {stats['glossary']} terms")
print(f"Metrics: {stats['metrics']} KPIs")
print(f"Datasets: {stats['datasets']} Gold tables")
print(f"Relationships: {stats['relationships']} join paths")

# Query with SPARQL
result = builder.sks.query("""
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    PREFIX sm: <https://semanticmedallion.dev/>
    SELECT ?label ?formula WHERE {
        ?m a sm:Metric ; skos:prefLabel ?label ; sm:formula ?formula .
    }
""")
for row in result.iter_rows():
    print(f"{row[0]}: {row[1]}")
```

### Use the AI Agent Tools

```python
from ai_interface.agent_tools import lookup_glossary, get_metric_formula
import json

# Look up what "Repetitive Loss" means
result = json.loads(lookup_glossary("Repetitive Loss"))
for entry in result["entries"]:
    print(f"{entry['label']}: {entry['definition']}")

# Get the SQL formula for Premium Adequacy
result = json.loads(get_metric_formula("Premium Adequacy"))
print(result["metrics"][0]["formula_sql"])
# -> SUM(annual_premium) / NULLIF(SUM(expected_annual_loss), 0)
```

### Validate the Knowledge Graph

```python
from semantic.shacl_shapes import validate_from_sks

# SHACL validation
conforms, report = validate_from_sks(builder.sks)
if conforms:
    print("Knowledge graph passes all SHACL constraints")
else:
    print(f"Validation failed: {report[:500]}")
```

---

## Running Tests

```bash
# All tests (93 tests, 100% pass rate)
pytest tests/ -v

# Specific test files
pytest tests/test_semantic_maplib.py -v    # Core engine (38 tests)
pytest tests/test_semantic_sparql.py -v    # SPARQL queries (25 tests)
pytest tests/test_agent_tools.py -v         # Agent tools (29 tests)

# With coverage
pytest tests/ --cov=semantic --cov=ai_interface --cov-report=html
```

**Test coverage**:
- Template registration and validation
- DataFrame -> RDF mapping (correct triple counts)
- SPARQL SELECT, query_one, query_list, ASK conversions
- Turtle, JSON-LD, NTriples, Parquet export
- Knowledge graph builder (full build, validation, export)
- All 8 agent tools (glossary, metrics, codes, joins, validation)
- Performance benchmarks (< 5s for 1000 concepts)

---

## Why This Is Unique in the Industry

1. **First Semantic Medallion**: Extends the Databricks medallion pattern with a formal W3C semantic layer. Not just metadata — an actual queryable RDF knowledge graph with SPARQL endpoint.

2. **maplib-powered**: Uses the fastest RDF engine available (Rust + Apache Arrow). One library replaces rdflib + SPARQLWrapper + OWL-RL + manual serialization.

3. **AI-Native (Mosaic AI Agent Framework GA)**: The SKS teaches AI agents what data means. Business users ask questions in English — the agent uses Managed MCP tools to find the right tables, formulas, and joins automatically. Lakebase provides persistent memory across conversations.

4. **Sellable to Any Domain**: Swap `config/code_mappings.py` and the 10 Gold table definitions, and the framework works for healthcare, manufacturing, finance, supply chain — any industry with structured data and coded values.

5. **Production-Grade (June 2026)**: Auto-compaction, CDC, Unity Catalog governance, Lakeflow DP with incremental refresh, MLflow 3 tracing, CLEARS evaluation, AI Gateway with PII detection and guardrails — everything you need to run at scale.

6. **W3C Standards-Compliant**: SKOS for glossaries, DCAT for datasets, PROV for provenance, OTTR for mappings, SHACL for validation. Not a proprietary format — interoperable with enterprise knowledge graph systems.

---

## Extending to Other Domains

The framework is domain-agnostic by design. To adapt for a new domain:

1. **Update `config/code_mappings.py`**: Replace FEMA flood zone mappings with your domain's code dictionaries (e.g., ICD-10 codes for healthcare, NAICS for manufacturing).

2. **Update Gold table definitions**: Replace the 10 NFIP-specific Gold tables in `gold/dlt_gold_pipeline.py` with your domain's aggregation logic. Uses the Lakeflow DP API (`@dp.materialized_view()`).

3. **Update metrics catalog**: Replace NFIP KPIs in `semantic/knowledge_graph_builder.py`'s `METRICS_CATALOG` with your domain's metrics.

4. **Update glossary**: Replace the 15 NFIP glossary entries with your domain's business terminology.

5. **Redeploy**: `databricks bundle deploy`

The OTTR templates, maplib engine, SPARQL query library, SHACL shapes, and Agent tools **remain unchanged** -- they work with any domain's data.

---

## Requirements

- Python 3.10+
- Databricks workspace with Unity Catalog
- Databricks Runtime 17.3 LTS+ (Spark 4.0.0, supported through Oct 2028)
- DBR 18 Beta (Spark 4.1.0) for latest features
- Databricks CLI >= v0.295.0 (for Declarative Automation Bundles)
- PAT token with CREATE CATALOG, CREATE SCHEMA, CREATE TABLE, CREATE FUNCTION, CREATE VOLUME permissions

---

## License

MIT -- sell it, extend it, build on it.

---

**Built with [maplib](https://pypi.org/project/maplib/) -- Rust-backed RDF knowledge graphs for the data age.**
