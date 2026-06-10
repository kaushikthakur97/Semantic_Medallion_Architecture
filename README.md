# 🏛️ Semantic Medallion Architecture

**Production-ready, Databricks-native, W3C Semantic Web framework for data lakehouses.**

**ARCHITECTURAL UPGRADE (June 2026):** Gold tables are now **auto-generated from the semantic layer** — the AI Agent can CREATE analytical views on demand, not just query existing ones. Business documents are indexed as **vector embeddings** for semantic search. IRI minting is **centralized and automated**.

[![Tests](https://img.shields.io/badge/tests-239%20passed-brightgreen)](tests/)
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

## Why This Is Unique in the Industry

1. **First Semantic Medallion**: Extends the Databricks medallion pattern with a formal W3C semantic layer. Not just metadata — an actual queryable RDF knowledge graph with SPARQL endpoint.

2. **maplib-powered**: Uses the fastest RDF engine available (Rust + Apache Arrow). One library replaces rdflib + SPARQLWrapper + OWL-RL + manual serialization.

3. **AI-Native (Mosaic AI Agent Framework GA)**: The SKS teaches AI agents what data means. Business users ask questions in English — the agent uses Managed MCP tools to find the right tables, formulas, and joins automatically. Lakebase provides persistent memory across conversations.

4. **Gold Tables Auto-Generated from Semantic Layer** (NEW June 2026): Gold tables are no longer hand-coded. `gold_generator.py` reads the semantic layer (metric formulas, silver schemas, join paths) and auto-generates complete Gold table configurations. The AI Agent can create new analytical views on demand — "Give me Claims Frequency by occupancy and state" → Agent generates the Gold table.

5. **Vector Embeddings for Business Documents** (NEW June 2026): Regulatory documents (NFIP Manual, CRS Guide, insurance glossary) are parsed into chunks and indexed as vector embeddings. The Agent retrieves relevant regulatory context via semantic search — not just keyword matching. Grounds AI responses in authoritative business documents.

6. **Sellable to Any Domain**: Swap `config/code_mappings.py` and the 10 Gold table definitions, and the framework works for healthcare, manufacturing, finance, supply chain — any industry with structured data and coded values.

7. **Production-Grade (June 2026)**: Auto-compaction, CDC, Unity Catalog governance, Lakeflow DP with incremental refresh, MLflow 3 tracing, CLEARS evaluation, AI Gateway with PII detection and guardrails — everything you need to run at scale.

8. **W3C Standards-Compliant**: SKOS for glossaries, DCAT for datasets, PROV for provenance, OTTR for mappings, SHACL for validation. Centralized IRI minting following W3C Linked Data best practices. Not a proprietary format — interoperable with enterprise knowledge graph systems.

---

## Architecture Diagram

```
╔══════════════════════════════════════════════════════════════════════════════════════════════════════╗
║                              SEMANTIC MEDALLION — COMPLETE ARCHITECTURE                              ║
║                        Data Flows, Semantic Flows, and Component Interconnections                     ║
╚══════════════════════════════════════════════════════════════════════════════════════════════════════╝

                                    ┌──────────────────────────────────────┐
                                    │           USER INTERFACE              │
                                    │                                      │
                                    │  "What's the loss ratio in FL?"      │
                                    │  "Create a Claims Frequency view     │
                                    │   by state, zone, and year"          │
                                    └──────────────────┬───────────────────┘
                                                       │
                              ┌────────────────────────┼──────────────────────────────┐
                              │                        ▼                              │
                              │  ┌─────────────────────────────────────────────────┐  │
                              │  │          AI AGENT (Mosaic AI Agent Framework)    │  │
                              │  │   13 Managed MCP Tools • AI Gateway • Lakebase   │  │
                              │  │    DBSQL Execution • MLflow 3 Tracing • CLEARS   │  │
                              │  │                                                  │  │
                              │  │  ┌───────────────────────┐ ┌──────────────────┐  │  │
                              │  │  │   QUERY TOOLS (8)     │ │  GEN TOOLS (5)   │  │  │
                              │  │  │                       │ │                  │  │  │
                              │  │  │  lookup_glossary      │ │  generate_gold   │  │  │
                              │  │  │  get_metric_formula   │ │  _table          │  │  │
                              │  │  │  resolve_code         │ │  list_metrics    │  │  │
                              │  │  │  find_join_path       │ │  _available      │  │  │
                              │  │  │  list_datasets        │ │  list_silver     │  │  │
                              │  │  │  query_semantic_graph │ │  _schemas        │  │  │
                              │  │  │  validate_sql_against │ │  find_gold       │  │  │
                              │  │  │  _semantics           │ │  _config         │  │  │
                              │  │  │  get_semantic_context │ │  deploy_gold     │  │  │
                              │  │  │                       │ │  _table          │  │  │
                              │  │  └───────────┬───────────┘ └────────┬─────────┘  │  │
                              │  └──────────────┼──────────────────────┼────────────┘  │
                              │                 │                      │               │
                              │    ┌────────────┼──────────────────────┼────────┐      │
                              │    │            ▼                      ▼        │      │
                              │    │  ┌──────────────────────────────────────┐  │      │
                              │    │  │       QUERY & GENERATION FLOW        │  │      │
                              │    │  │                                      │  │      │
                              │    │  │  QUERY:  Question → Glossary →       │  │      │
                              │    │  │          Formula → Join Path →       │  │      │
                              │    │  │          SQL Gen → Validate →        │  │      │
                              │    │  │          Execute → Answer            │  │      │
                              │    │  │                                      │  │      │
                              │    │  │  CREATE: "Create table for X" →      │  │      │
                              │    │  │          generate_gold_table() →     │  │      │
                              │    │  │          deploy_gold_table() →       │  │      │
                              │    │  │          New Gold table live         │  │      │
                              │    │  └──────────────────────────────────────┘  │      │
                              │    └────────────────────┬─────────────────────────┘      │
                              │                         │                                │
                              │                         ▼                                │
                              │  ┌───────────────────────────────────────────────────┐   │
                              │  │           SEMANTIC KNOWLEDGE SPACE (SKS)            │   │
                              │  │       Unity Catalog: semantic_medallion.semantic     │   │
                              │  │                                                     │   │
                              │  │  ┌──────────────────────────────────────────────┐  │   │
                              │  │  │        RDF KNOWLEDGE GRAPH ENGINE             │  │   │
                              │  │  │        maplib (Rust) + Polars + Arrow         │  │   │
                              │  │  │                                               │  │   │
                              │  │  │  ┌─────────┐ ┌─────────┐ ┌──────────────┐   │  │   │
                              │  │  │  │  SKOS   │ │  DCAT   │ │    PROV      │   │  │   │
                              │  │  │  │Glossary │ │Dataset  │ │ Provenance   │   │  │   │
                              │  │  │  │Concepts │ │Catalog  │ │  Tracking    │   │  │   │
                              │  │  │  └─────────┘ └─────────┘ └──────────────┘   │  │   │
                              │  │  │  ┌─────────┐ ┌─────────┐ ┌──────────────┐   │  │   │
                              │  │  │  │ sm:     │ │  OTTR   │ │   SHACL      │   │  │   │
                              │  │  │  │Metric   │ │Template │ │ Validation   │   │  │   │
                              │  │  │  │Formulas │ │ Engine  │ │  Shapes      │   │  │   │
                              │  │  │  └─────────┘ └─────────┘ └──────────────┘   │  │   │
                              │  │  │                                               │  │   │
                              │  │  │  ┌──────────────────────────────────────┐    │  │   │
                              │  │  │  │    SPARQL Query Engine (Oxigraph)     │    │  │   │
                              │  │  │  │    30+ pre-built queries for AI Agent │    │  │   │
                              │  │  │  └──────────────────────────────────────┘    │  │   │
                              │  │  └──────────────────────────────────────────────┘  │   │
                              │  │                                                     │   │
                              │  │  ┌─────────────────────┐  ┌──────────────────────┐ │   │
                              │  │  │    IRI MINTER        │  │   VECTOR STORE       │ │   │
                              │  │  │  iri_minting.py      │  │ vector_embeddings.py │ │   │
                              │  │  │                     │  │                      │ │   │
                              │  │  │ • W3C Linked Data   │  │ • Business Docs →    │ │   │
                              │  │  │ • CURIEs (metric:   │  │   Chunks → Embeddings│ │   │
                              │  │  │   loss-ratio)       │  │ • Cosine Similarity  │ │   │
                              │  │  │ • Auto-minting from │  │   Semantic Search    │ │   │
                              │  │  │   metadata          │  │ • Topic Filtering    │ │   │
                              │  │  │ • Registry tracking │  │ • LLM Context Ground │ │   │
                              │  │  └──────────┬──────────┘  └──────────┬───────────┘ │   │
                              │  └─────────────┼────────────────────────┼─────────────┘   │
                              │                │                        │                 │
                              └────────────────┼────────────────────────┼─────────────────┘
                                               │                        │
                   ╔═══════════════════════════╪════════════════════════╪══════════════╗
                   ║     GOLD GENERATOR        │                        │              ║
                   ║   gold_generator.py        ▼                        │              ║
                   ║  ┌─────────────────────────────────────────────┐    │              ║
                   ║  │  Reads semantic layer and generates         │    │              ║
                   ║  │  complete, executable Gold table configs    │    │              ║
                   ║  │                                             │    │              ║
                   ║  │  Inputs:  Metric Formulas (from SKS)        │    │              ║
                   ║  │           Silver Schemas (field inventory)  │◄───┘              ║
                   ║  │           Entity Relationships (join paths) │                   ║
                   ║  │           Business Glossary (definitions)   │                   ║
                   ║  │                                             │                   ║
                   ║  │  Outputs: GoldTableConfig                   │                   ║
                   ║  │           → to_sql()                        │                   ║
                   ║  │           → to_pyspark_code()               │                   ║
                   ║  │           → to_metric_dict()                │                   ║
                   ║  │           → export_pyspark()                │                   ║
                   ║  └─────────────────────┬───────────────────────┘                   ║
                   ╚════════════════════════╪══════════════════════════════════════════╝
                                            │
         ╔══════════════════════════════════╪══════════════════════════════════════════╗
         ║                         DATA PLANE — MEDALLION LAYERS                        ║
         ║                                                                              ║
         ║  ┌───────────────────────────────────────────────────────────────────────┐  ║
         ║  │                    GOLD LAYER (Analytical Aggregates)                   │  ║
         ║  │              Unity Catalog: semantic_medallion.gold.*                   │  ║
         ║  │                                                                         │  ║
         ║  │  Auto-generated from semantic metrics + Silver source tables            │  ║
         ║  │  Lakeflow Declarative Pipelines: @dp.materialized_view()                │  ║
         ║  │  CDC enabled • Auto-compaction • Incremental refresh                    │  ║
         ║  │  Built on Spark 4.0+ (DBR 17.3 LTS)                                    │  ║
         ║  └───────────────────────────────┬───────────────────────────────────────┘  ║
         ║                                  │                                          ║
         ║                                  │  ┌──────────────────────────────────┐   ║
         ║                                  │  │  KNOWLEDGE GRAPH BUILDER          │   ║
         ║                                  │  │  knowledge_graph_builder.py       │   ║
         ║                                  │  │                                    │   ║
         ║                                  │  │  Reads:  code_mappings.py          │   ║
         ║                                  │  │          METRICS_CATALOG           │   ║
         ║                                  │  │          GOLD_TABLE_CATALOG        │   ║
         ║                                  │  │          ENTITY_RELATIONSHIPS      │   ║
         ║                                  │  │          GLOSSARY_ENTRIES          │   ║
         ║                                  │  │                                    │   ║
         ║                                  │  │  Builds: RDF triples via OTTR      │   ║
         ║                                  │  │          templates → SKS Graph     │   ║
         ║                                  │  │  Exports: Turtle • JSON-LD •       │   ║
         ║                                  │  │           NTriples • Parquet       │   ║
         ║                                  │  └──────────────────┬─────────────────┘   ║
         ║                                  │                     │                     ║
         ║                                  ▼                     │                     ║
         ║  ┌───────────────────────────────────────────────────────────────────────┐  ║
         ║  │                    SILVER LAYER (Validated & Clean)                     │  ║
         ║  │              Unity Catalog: semantic_medallion.silver.*                 │  ║
         ║  │                                                                         │  ║
         ║  │  ┌───────────────────────────┐   ┌──────────────────────────────────┐  │  ║
         ║  │  │     QUALITY ENGINE        │   │       DOMAIN VALIDATOR            │  │  ║
         ║  │  │  silver/quality_engine.py │   │  silver/quality_engine.py         │  │  ║
         ║  │  │                           │   │                                  │  │  ║
         ║  │  │  • Type casting           │   │  • Loads domain rules from        │  │  ║
         ║  │  │  • Deduplication          │   │    config/code_mappings.py        │◄─┘  ║
         ║  │  │  • Null categorization    │   │  • Merges with SKS concept        │     ║
         ║  │  │  • Range validation       │   │    schemes (SKOS)                 │     ║
         ║  │  │  • Quarantine routing     │   │  • Quarantines invalid records    │     ║
         ║  │  └───────────────────────────┘   └──────────────────────────────────┘     ║
         ║  └───────────────────────────────┬───────────────────────────────────────┘  ║
         ║                                  │                                          ║
         ║                                  ▼                                          ║
         ║  ┌───────────────────────────────────────────────────────────────────────┐  ║
         ║  │                    BRONZE LAYER (Immutable Raw Data)                    │  ║
         ║  │              Unity Catalog: semantic_medallion.bronze.*                 │  ║
         ║  │                                                                         │  ║
         ║  │  Append-only inserts • Partitioned by state • CDC enabled               │  ║
         ║  │  Metadata envelope on every row:                                        │  ║
         ║  │    _ingested_at (timestamp) • _batch_id (UUID) • _source_url (string)   │  ║
         ║  └───────────────────────────────┬───────────────────────────────────────┘  ║
         ║                                  │                                          ║
         ╚══════════════════════════════════╪══════════════════════════════════════════╝
                                            │
         ┌──────────────────────────────────┼──────────────────────────────────────┐
         │                     EXTERNAL INPUTS                                      │
         │                                                                          │
         │  ┌─────────────────────────────────┐  ┌──────────────────────────────┐  │
         │  │     FEMA OpenFEMA API            │  │   BUSINESS DOCUMENTS          │  │
         │  │  fema_api_client.py              │  │  business_docs_ingestion.py   │  │
         │  │                                  │  │                               │  │
         │  │  Datasets:                       │  │  • NFIP Flood Insurance       │  │
         │  │  • NFIP Claims (FimaNfipClaims)  │  │    Manual (PDF)               │  │
         │  │  • NFIP Policies                 │  │  • CRS Coordinator's Guide    │  │
         │  │  • Multi-Loss Properties         │  │  • Insurance Glossary         │  │
         │  │  • Community Information         │  │  • Regulatory Guidelines      │  │
         │  │                                  │  │                               │  │
         │  │  Features:                       │  │  Pipeline:                    │  │
         │  │  • Paginated streaming ingest    │  │  PDF/HTML → Parse → Chunk     │  │
         │  │  • Checkpoint/resume support     │  │  → EmbeddingGenerator →       │  │
         │  │  • Metadata drift detection      │  │  VectorStore → Semantic       │  │
         │  │  • SHA-256 content hashing       │  │  Search → LLM Context         │  │
         │  └─────────────────────────────────┘  └──────────────────────────────┘  │
         │                                                                          │
         └──────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────────────┐
│                              ORCHESTRATION & DEPLOYMENT                                │
│                                                                                       │
│  ┌────────────────────────┐  ┌─────────────────────────┐  ┌────────────────────────┐ │
│  │   PIPELINE RUNNER       │  │   DATABRICKS DEPLOY      │  │   CONFIGURATION        │ │
│  │ pipeline_runner.py      │  │                          │  │                        │ │
│  │                         │  │  databricks.yml bundle   │  │  config/settings.py    │ │
│  │  End-to-end execution:  │  │  ┌────────────────────┐  │  │  • Databricks workspace│ │
│  │  Bronze → Silver →      │  │  │ Unity Catalog      │  │  │  • Spark 4.0 config   │ │
│  │  Gold → SKS → Export    │  │  │ Schemas & Volumes  │  │  │  • maplib settings    │ │
│  │  Checkpoint/resume      │  │  │ Lakeflow DP Pipe   │  │  │  • AI Agent config    │ │
│  │  Error handling/retry   │  │  │ Workflow (8 tasks) │  │  │  • FEMA API params    │ │
│  │                         │  │  │ Model Serving EP   │  │  │  • IRI base URLs      │ │
│  │                         │  │  │ Quality Monitors   │  │  │                        │ │
│  │                         │  │  │ Notebooks          │  │  │  config/code_mappings  │ │
│  │                         │  │  └────────────────────┘  │  │  • Domain codes        │ │
│  │                         │  │  $ databricks bundle     │  │  • Flood zone mappings │ │
│  │                         │  │    deploy && run         │  │  • CRS class tiers     │ │
│  └────────────────────────┘  └─────────────────────────┘  └────────────────────────┘ │
│                                                                                       │
└──────────────────────────────────────────────────────────────────────────────────────┘
```
---

## Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/kaushikthakur97/Semantic_Medallion_Architecture.git
cd Semantic_Medallion_Architecture

# 2. Set your Databricks credentials
echo "https://your-workspace.cloud.databricks.com/?o=YOUR_WORKSPACE_ID" > .env
echo "dapi_your_pat_token_here" >> .env

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the full pipeline locally (no Databricks needed — uses local Delta Lake)
python -m orchestration.pipeline_runner

# 5. Run the test suite (239 tests)
pytest tests/ -v

# 6. Deploy to Databricks
databricks bundle deploy
databricks bundle run semantic_medallion_pipeline
```

> 💡 **Local mode**: The entire pipeline runs locally without a Databricks workspace. maplib, PySpark, and local Delta Lake handle everything end-to-end. Steps 5-6 (bundle deploy + agent) require a Databricks workspace.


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

**What happens**: Gold tables are **auto-generated from the semantic layer** by `gold/gold_generator.py`, which reads metric formulas, Silver schemas, and entity relationships to produce complete `GoldTableConfig` objects. Each config generates both SQL and PySpark. The Lakeflow Declarative Pipeline in `gold/dlt_gold_pipeline.py` (using `@dp.materialized_view()`) provides reference implementations. All tables have auto-compaction and CDC enabled. Built on Spark 4.0+ (DBR 17.3 LTS).

**Gold Tables** (auto-generated; domain-specific — these represent the FEMA insurance example):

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
| `gold_risk_scoring` | Per-property risk scores | **Composite Risk Score** (0-100)**

---

### Step 4: Semantic Knowledge Space — Build, Validate & Export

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
- **SKOS Concepts**: Business glossary terms with definitions
- **sm:Metric instances**: KPIs with executable SQL formulas
- **dcat:Dataset entries**: All Gold tables with descriptions
- **sm:Relationship entries**: Join paths with cardinalities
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

#### Query the Knowledge Graph with SPARQL

```python
# Build locally and explore with SPARQL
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

#### Validate the Knowledge Graph with SHACL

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

### Step 5: AI Agent — Natural Language Querying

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

**13 Agent Tools** (8 Query + 5 Gold Generation — NEW):

| Tool | Category | What It Does |
|---|---|---|
| `lookup_glossary(term)` | Query | Find business definitions |
| `get_metric_formula(name)` | Query | Get SQL formula for a KPI |
| `resolve_code(field, value)` | Query | Decode a coded field |
| `find_join_path(table_a, table_b)` | Query | Find how to join two tables |
| `list_datasets()` | Query | List all Gold tables |
| `query_semantic_graph(sparql)` | Query | Explore the RDF graph |
| `validate_sql_against_semantics(sql)` | Query | Check SQL correctness |
| `get_semantic_context()` | Query | Full semantic landscape |
| **`generate_gold_table(metric, dims)`** | 🆕 **Generation** | **CREATE a new Gold table from a metric** |
| **`list_metrics_available()`** | 🆕 **Generation** | **List all metrics that can become Gold tables** |
| **`list_silver_schemas()`** | 🆕 **Generation** | **Show available Silver source fields** |
| **`find_gold_config(table)`** | 🆕 **Generation** | **Retrieve an existing Gold table's full config** |
| **`deploy_gold_table(table, mode)`** | 🆕 **Generation** | **Deploy a generated Gold table to the pipeline** |

#### Using Agent Tools Directly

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

---

### Step 6: Gold Table Auto-Generation (NEW — Architectural Fix)

**This is the key architectural fix.** Gold tables are no longer hand-coded. They're auto-generated from the semantic layer:

```python
from gold.gold_generator import GoldConfigGenerator

# The generator reads the semantic layer (metric formulas, silver schemas,
# entity relationships) and produces complete, executable Gold table configs.
gen = GoldConfigGenerator()
gen.load_semantic_layer()        # Read metric formulas, relationships, glossary
configs = gen.generate_all()     # Auto-generate all Gold tables from semantic metrics

# Each config is fully executable
for cfg in configs:
    print(f"{cfg.table_name}: {len(cfg.dimensions)} dims, {len(cfg.measures)} measures")
    print(cfg.to_sql())          # Get the SQL
    print(cfg.to_pyspark_code()) # Get the Lakeflow DP code

# The AI Agent can create Gold tables ON DEMAND
config = gen.generate_for_metric("Claims Frequency", dimensions=["state", "year"])
print(f"Generated: {config.table_name}")
print(config.to_sql())
# -> SELECT state, year, COUNT(claimNumber) / NULLIF(COUNT(DISTINCT policyNumber), 0)
#    AS claims_frequency FROM silver_claims GROUP BY state, year

# Export all as executable PySpark
gen.export_pyspark("gold/generated_tables.py")  # Ready to deploy!
```

**What this fixes**: The previous architecture had metric formulas defined in the semantic layer but duplicated as hardcoded PySpark in `dlt_gold_pipeline.py`. Now, define a metric once in the semantic catalog → the generator creates the Gold table → the Agent can create new ones on user request.

---

### Step 7: Business Document Vector Search (NEW)

**Regulatory documents become searchable.** The semantic layer now ingests business documents (NFIP Manual, CRS Guide, insurance glossary) and indexes them as vector embeddings:

```python
from semantic.business_docs_ingestion import ingest_business_docs
from semantic.vector_embeddings import EmbeddingGenerator, VectorStore

# Ingest regulatory documents
ingest_business_docs(download=True)
# -> 5 documents → 25 parsed chunks with topics

# Build vector index
gen = EmbeddingGenerator()
gen.initialize()
store = VectorStore(gen)
store.index_from_json("data/semantic/business_docs/document_chunks.json")

# Semantic search — find relevant regulatory context
results = store.search("What defines a repetitive loss property?", top_k=3)
for r in results:
    print(f"[{r.rank}] {r.chunk.doc_title}: {r.chunk.section} (score={r.score:.3f})")
    print(f"    {r.chunk.chunk_text[:200]}...")

# Search results are formatted as LLM context for the Agent
context = store.search_with_context("How are flood zones classified?")
# The Agent uses this context to ground its responses in authoritative documents
```

**Architecture**: Business documents (PDF/HTML) → Parsed chunks → Vector embeddings → Semantic search → Retrieved context → LLM grounding. This closes the gap between unstructured business knowledge and structured AI responses.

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
│   ├── iri_minting.py                      # 🆕 Centralized IRI generation (W3C Linked Data standards)
│   ├── vector_embeddings.py                # 🆕 Business document → embeddings → semantic search
│   ├── business_docs_ingestion.py          # 🆕 Regulatory document download, parsing, chunking
│   ├── sparql_queries.py                   # 30+ pre-built SPARQL queries for common lookups
│   └── shacl_shapes.py                     # SHACL validation shapes (pyshacl)
│
├── gold/                                   # GOLD LAYER (auto-generated from semantic layer)
│   ├── gold_generator.py                   # 🆕 Auto-generates Gold tables from semantic layer metrics
│   ├── dlt_gold_pipeline.py                # Lakeflow DP pipeline — Gold tables (reference implementation)
│   └── risk_scoring_engine.py              # Composite risk scoring (0-100) with weighted factors
│
├── ai_interface/                           # AI INTERFACE LAYER (Mosaic AI Agent Framework)
│   ├── databricks_agent.py                 # Mosaic AI Agent (Managed MCP + Lakebase + AI Gateway)
│   ├── agent_tools.py                      # 13 Managed MCP tools (8 query + 5 Gold generation)
│   ├── gold_generation_tools.py            # 🆕 Agent tools for creating Gold tables on demand
│   └── query_engine.py                     # NL->SQL engine (reads from semantic layer RDF)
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
├── tests/                                  # COMPREHENSIVE TEST SUITE (239 tests, 100% pass)
│   ├── test_gold_generator.py              # 🆕 Gold auto-generation, IRI minting, agent tools, vectors
│   ├── test_semantic_maplib.py             # Core engine: templates, mapping, SPARQL, export
│   ├── test_semantic_sparql.py             # 30+ SPARQL queries: glossary, metrics, codes
│   └── test_agent_tools.py                 # 13 agent tools: glossary, metrics, codes, Gold gen
│
└── data/                                   # Local data storage (for development mode)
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

## Deployment

Once you've completed the [Quick Start](#quick-start) setup, deploy to your Databricks workspace with a single command:

```bash
databricks bundle deploy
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
| Model Serving Endpoint | Mosaic AI Agent with 13 Managed MCP tools |
| Quality Monitors | Lakehouse Monitoring on Gold tables |
| Notebooks | Interactive exploration |

### Pipeline Schedule

The workflow runs on a **monthly schedule** (0:00 on the 1st, America/New_York timezone), matching FEMA's data refresh cadence. Ad-hoc runs can be triggered via `databricks bundle run`.

---

## Domain Onboarding Guide — From Zero to Semantic Medallion

This guide walks through the **thought process, artifacts, and automation boundaries** for onboarding a new business domain onto the Semantic Medallion Architecture. Whether you're bringing healthcare claims, manufacturing IoT data, supply chain logistics, or financial trades — the framework is domain-agnostic, but **the quality of the semantic layer depends on the quality of the business knowledge you feed it**.

> **Key principle**: The code (OTTR templates, maplib engine, SPARQL queries, SHACL shapes, Agent tools) stays unchanged across domains. What changes is the **business knowledge** you inject. This guide helps you gather and structure that knowledge efficiently.

---

### Onboarding Flow — The Big Picture

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                         DOMAIN ONBOARDING LIFECYCLE                                   │
│                                                                                       │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐
│  │ PHASE 0  │    │ PHASE 1  │    │ PHASE 2  │    │ PHASE 3  │    │ PHASE 4  │    │ PHASE 5  │
│  │ DISCOVER │───▶│ HARVEST  │───▶│   MAP    │───▶│  DEFINE  │───▶│  BUILD   │───▶│ VALIDATE │
│  │          │    │          │    │          │    │          │    │          │    │ & DEPLOY │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘    └──────────┘    └──────────┘
│       │              │              │              │              │              │
│       ▼              ▼              ▼              ▼              ▼              ▼
│  ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐
│  │What data│   │Gather   │   │Map codes│   │Define   │   │Generate │   │SHACL    │
│  │exists?  │   │field    │   │to biz   │   │KPIs with│   │OTTR     │   │validate │
│  │Who owns │   │metadata │   │meanings │   │SQL      │   │templates│   │Run tests│
│  │it?      │   │from     │   │         │   │formulas │   │Build RDF│   │Agent QA │
│  │What     │   │Collibra/│   │         │   │         │   │graph    │   │Deploy   │
│  │questions│   │Alation  │   │         │   │         │   │         │   │bundle   │
│  │matter?  │   │         │   │         │   │         │   │         │   │         │
│  └─────────┘   └─────────┘   └─────────┘   └─────────┘   └─────────┘   └─────────┘
│                                                                                       │
│  ╔═══════════════════════════════════════════════════════════════════════════════════╗
│  ║  LEGEND:  🧑 = Manual (SME required)   🤖 = Automated (tooling)   📋 = Import    ║
│  ╚═══════════════════════════════════════════════════════════════════════════════════╝
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

### Phase 0: Domain Discovery — "What Are We Even Modeling?"

**Goal**: Understand the business domain before touching any code.

```
🧑 MANUAL — Business Stakeholder Workshop (2-4 hours)
│
├── Q1: What business questions do users ask that currently take hours/days to answer?
│       → These become your Gold table aggregations and Agent query patterns
│
├── Q2: What are the source systems? (ERP, CRM, IoT, vendor APIs, data warehouse)
│       → These become your Bronze ingestion endpoints
│
├── Q3: What coded/encoded fields exist? (status codes, category IDs, type enums)
│       → These become your SKOS ConceptSchemes in config/code_mappings.py
│       → Example: "order_status has values 1,2,3,4,5. What do they mean?"
│
├── Q4: What KPIs does the business actually track? (not data team metrics — BUSINESS metrics)
│       → These become sm:Metric instances with SQL formulas
│       → Ask: "If you could only see 10 numbers every morning, what would they be?"
│
├── Q5: What do people argue about? ("Is churn counted at cancellation or non-renewal?")
│       → These become glossary definitions that settle debates definitively
│
├── Q6: Is there an existing data catalog? (Collibra, Alation, Atlan, DataHub, Purview)
│       → This determines Phase 1 approach — import vs build-from-scratch
│
└── OUTPUT: 1-page Domain Brief with: data sources, top 10 questions, top 10 KPIs,
           code fields needing mapping, catalog inventory
```

**What you produce from Phase 0**:

| Artifact | Format | Owner | Example |
|---|---|---|---|
| Domain Brief | 1-pager doc | Business lead + Data lead | "Claims domain: FEMA NFIP data, 4 source tables, 10 KPIs, 5 coded fields" |
| Question Catalog | Spreadsheet | Business users | "What is the loss ratio by state and flood zone over the last 5 years?" |
| Source System Inventory | Spreadsheet | Data engineers | "FEMA API → bronze_nfip_claims, Oracle DB → bronze_policy_admin" |
| KPI Dictionary (draft) | Spreadsheet | Business analysts | "Loss Ratio = Claims Paid / Premiums. Owner: Actuarial." |
| Catalog Assessment | Checklist | Data governance | "Collibra: YES (field descriptions + glossary). Alation: NO." |

---

### Phase 1: Metadata Harvesting — "What Does Each Field Mean?"

**Goal**: Gather every piece of metadata about your data — field descriptions, valid values, business rules, lineage. This is where **Collibra, Alation, and other catalogs** become critical input.

#### The Metadata Landscape

```
                    ┌──────────────────────────────────────────────┐
                    │         METADATA SOURCES (Phase 1)            │
                    │                                               │
   🧑 Manual ──────┤  • SME interviews ("What does this column     │
                    │    actually track?")                          │
                    │  • Spreadsheet-based field inventories        │
                    │  • Tribal knowledge documentation             │
                    │                                               │
   📋 Import ──────┤  • Collibra Business Glossary → SKOS glossary  │
                    │  • Alation field descriptions → DCAT metadata │
                    │  • Atlan column-level lineage → provenance    │
                    │  • DataHub tags → SKOS altLabels              │
                    │  • Purview classifications → concept schemes  │
                    │  • Excel/CSV data dictionaries → code maps    │
                    │  • JSON/YAML schema registries → validation   │
                    │                                               │
   🤖 Automated ───┤  • Spark schema inference (column names, types)│
                    │  • Profile: null %, distinct count, min/max   │
                    │  • FK detection via column name similarity     │
                    │  • Pattern detection (regex on coded values)  │
                    └──────────────────────────────────────────────┘
```

#### Collibra / Alation Integration Pattern

If your organization uses a data catalog, **do not recreate metadata manually**. Import it:

```python
# === PATTERN: Collibra Glossary → SKS Glossary ===
# Collibra exports business terms via REST API. Map to SKOS Concepts.

# Step 1: Fetch from Collibra
# GET /rest/2.0/businessTerms?domainId=claims-domain
collibra_terms = fetch_collibra_glossary(domain="Claims Domain")

# Step 2: Transform to SKS glossary format
# Collibra term → SKOS Concept
for term in collibra_terms:
    sks_glossary_entry = {
        "pref_label": term.display_name,         # "Loss Ratio"
        "definition": term.description,          # "Ratio of claims paid..."
        "alt_labels": term.synonyms,             # ["LR", "claims ratio"]
        "concept_scheme": "Business Glossary",
        "source": f"Collibra:{term.asset_id}",   # Provenance!
    }

# === PATTERN: Alation Field Descriptions → DCAT Metadata ===
# Alation provides column-level descriptions via API/export

# Step 1: Export from Alation
# GET /integration/v1/article/?type=column&schema=claims
alation_fields = fetch_alation_columns(schema="claims")

# Step 2: Map to DCAT dataset descriptions
for field in alation_fields:
    column_metadata = {
        "column_name": field.name,               # "ratedFloodZone"
        "description": field.description,         # "FEMA flood zone designation..."
        "data_type": field.data_type,             # "STRING"
        "valid_values": field.picklist_values,    # ["A", "AE", "VE", "X", ...]
        "steward": field.steward,                 # "actuarial@company.com"
    }

# Step 3: Auto-generate code mappings from picklists
# If Alation has picklist values for a column, turn them into a SKOS ConceptScheme
if column_metadata["valid_values"]:
    generate_code_mapping(
        field_name=field.name,
        values=column_metadata["valid_values"],
        source=f"Alation:{field.article_id}"
    )
```

**What the automated import handles**:

| Catalog | What Gets Imported | Maps To |
|---|---|---|
| **Collibra** | Business terms, definitions, synonyms, domains, stewards | `skos:Concept`, `skos:prefLabel`, `skos:definition`, `skos:altLabel`, `dct:source` |
| **Alation** | Column descriptions, picklists, data types, owners, lineage | `dcat:Dataset` metadata, `skos:ConceptScheme` codes, `prov:wasDerivedFrom` |
| **Atlan** | Column-level lineage, tags, popularity metrics | `prov:wasDerivedFrom`, `sm:usageCount` |
| **DataHub** | Tags, glossary terms, schema metadata | `skos:altLabel`, `dct:description` |
| **Purview** | Classifications, sensitivity labels, schema | `sm:sensitivityLevel`, `dct:description` |
| **Excel/CSV** | Data dictionaries (the most common!): column name, type, description, valid values | Everything above, just parsed differently |

> **⚠️ Important**: Imported metadata is a **starting point**, not the finish line. Catalogs often contain stale, incomplete, or conflicting descriptions. Phase 3 (SME review) is where imported metadata gets validated and enriched.

#### 🤖 What Phase 1 Automates

```
AUTOMATED (no human needed):
├── Schema inference from source tables (column names, types, nullability)
├── Data profiling: null %, distinct count, min/max, top-N values per column
├── Pattern detection on coded fields (regex: "is this field all [A-Z]{1,3}?")
├── FK candidate detection (column name + type matching across tables)
├── Collibra/Alation/Atlan/DataHub REST API pull (if credentials provided)
├── Excel/CSV data dictionary parser (if formatted consistently)
├── Glossary diff report: "5 new columns since last run, 2 columns removed"
└── Initial code mapping generation from profiled distinct values
```

**What Phase 1 produces**:

| Output | Format | What's In It |
|---|---|---|
| `domain_field_inventory.csv` | CSV | Every column across all source tables: name, type, null%, distinct values, detected pattern |
| `catalog_import_log.txt` | Text | What was pulled from Collibra/Alation, what matched, what was missing |
| `missing_descriptions.txt` | Text | Columns with NO description from any source — prioritised for SME review |
| `profile_report.html` | HTML | Interactive data profile: distributions, outliers, code value frequencies |

---

### Phase 2: Code Mapping — "What Do the Codes Mean?"

**Goal**: Author the `config/code_mappings.py` dictionary that translates every coded/encoded field value into business language.

#### The Thought Process

```
For EVERY column flagged as "coded" in Phase 1:

  ┌─────────────────────────────────────────────────────────────┐
  │ DECISION TREE: How to map this coded column                  │
  │                                                              │
  │  Does a formal reference list exist?                         │
  │  ├── YES 📋 → Import it                                      │
  │  │   • Collibra picklist → auto-import                       │
  │  │   • Alation allowed values → auto-import                  │
  │  │   • Reference table in source DB → SQL query to pull      │
  │  │   • ISO/industry standard → lookup table in code          │
  │  │   • API enum definition → parse from OpenAPI spec         │
  │  │                                                           │
  │  ├── PARTIALLY → Import + SME gap-fill                       │
  │  │   • Catalog has 80% of codes → import, then interview     │
  │  │   • Reference table exists but undocumented → SQL + ask   │
  │  │                                                           │
  │  └── NO 🧑 → SME interview                                   │
  │      • "What does status_code=3 mean?"                       │
  │      • "Are there undocumented values used in practice?"     │
  │      • "What does NULL mean in this column?"                 │
  └─────────────────────────────────────────────────────────────┘
```

#### Code Mapping Example (from our FEMA domain → your domain)

```python
# === In config/code_mappings.py ===
# This is the ONLY file you change for a new domain's code definitions.
# Format: { field_name: { code_value: "business meaning" } }

ALL_CODE_MAPPINGS = {
    # ── YOUR DOMAIN: Replace FEMA flood codes with your codes ──

    # Example: Healthcare
    "CLAIM_STATUS": {
        "01": "Submitted",
        "02": "Pending Review",
        "03": "Approved",
        "04": "Denied — Not Medically Necessary",
        "05": "Denied — Out of Network",
        "06": "Paid",
        "07": "Appealed",
        "99": "Archived",
    },

    # Example: Manufacturing
    "PRODUCTION_LINE_STATE": {
        "RUNNING":     "Normal operation",
        "IDLE":        "Line stopped, no active job",
        "MAINTENANCE": "Planned maintenance window",
        "ALARM":       "Fault condition, operator intervention needed",
        "STARVED":     "Waiting for upstream material",
        "BLOCKED":     "Downstream buffer full, cannot output",
    },

    # Example: Supply Chain
    "SHIPMENT_MODE": {
        "FTL":  "Full Truckload",
        "LTL":  "Less Than Truckload",
        "AIR":  "Air Freight",
        "OCN":  "Ocean Freight",
        "INT":  "Intermodal (rail + truck)",
        "LCL":  "Less Than Container Load",
        "PARCEL": "Small Package / Parcel Carrier",
    },
}
```

#### 🤖 What Phase 2 Automates

```
AUTOMATED (tooling does this):
├── Parse Collibra picklists → generate ALL_CODE_MAPPINGS entries
├── Parse Alation allowed-values → generate code mapping stubs
├── Query source DB reference tables → dump distinct (code, label) pairs
├── Regex-pattern detection → flag columns that look coded
│   Example: If all values match [A-Z]{1,3} or \d{1,2}, flag as "likely code"
├── Profile: list ALL distinct values for each coded column
├── Detect undocumented codes: "value 'X7' appears in 342 rows but has no mapping"
└── Generate mapping coverage report: "85% of values mapped, 15% undocumented"

🧑 MANUAL (SME required):
├── Validate auto-imported code meanings (catalogs can be stale!)
├── Provide business meaning when no catalog exists
├── Resolve conflicts: "Catalog says code=3 means 'Cancelled' but ops team says 'Voided'"
├── Add business nuance: "Is 'Pending' different from 'In Review'? What's the SLA?"
└── Define NULL semantics: "Does NULL mean 'not applicable', 'unknown', or 'not yet assigned'?"
```

---

### Phase 3: KPI & Metric Definition — "How Do We Measure Success?"

**Goal**: Create the `METRICS_CATALOG` with executable SQL formulas for every business KPI.

#### The Thought Process

```
🧑 MANUAL — Business Stakeholder Session (1-2 hours)

For each KPI from the Phase 0 question catalog:

  Q1: "What is the FORMULA?" (get it exactly — not "something divided by something")
      → BAD:  "Claims divided by premiums"     ← ambiguous
      → GOOD: "SUM(claims_paid) / NULLIF(SUM(premiums_earned), 0) * 100"
              └── specific columns ──┘ └── division safety ──┘ └── unit ──┘

  Q2: "What TABLE(S) does this come from?"
      → Single table or multi-table join?

  Q3: "What DIMENSIONS matter for slicing?"
      → By time? By geography? By product line? By customer segment?

  Q4: "What's a GOOD value vs a BAD value?"
      → Loss ratio: < 60% good, 60-80% acceptable, > 80% concerning, > 100% urgent
      → This becomes the agent's explanation context

  Q5: "What FILTERS are standard?"
      → "Exclude test policies." "Only active claims." "Exclude reinsurance."
      → These become default WHERE clauses

  Q6: "Does this metric have a REGULATORY definition?"
      → IRS, SEC, CMS, ISO, etc. — regulatory formulas get precedence
      → Cite the regulation in the metric's provenance
```

#### Metric Definition Format

```python
# === In semantic/knowledge_graph_builder.py ===
# Replace METRICS_CATALOG with your domain's KPIs

METRICS_CATALOG = [
    {
        "iri": "https://yourcompany.dev/metrics/OrderFillRate",
        "pref_label": "Order Fill Rate",
        "definition": (
            "Percentage of customer orders fulfilled completely from "
            "available inventory within the requested delivery window."
        ),
        "formula_sql": (
            "SUM(CASE WHEN order_status = 'FULFILLED' AND delivered_on_time = TRUE THEN 1 ELSE 0 END) "
            "/ NULLIF(COUNT(DISTINCT order_id), 0) * 100"
        ),
        "unit": "percentage",
        "good_direction": "higher",       # higher is better
        "threshold_good": 95.0,           # > 95% is good
        "threshold_bad": 80.0,            # < 80% needs attention
        "owner": "Supply Chain Analytics",
        "source": "Oracle ERP — ORDER_FULFILLMENT table",
        "regulatory_ref": None,
    },
    # ... repeat for each KPI (aim for 8-15 core metrics)
]
```

#### 🤖 What Phase 3 Automates

```
AUTOMATED:
├── Metric formula parser: detect common SQL patterns (SUM, COUNT, AVG, window functions)
├── Formula validation: "Does the SQL reference tables that exist in the Gold schema?"
├── NULLIF injection: auto-wrap denominators with NULLIF(..., 0) for safety
├── Cross-reference: "Metric A uses column X but that column has no glossary entry"
├── Unit consistency check: "Metric says 'percentage' but formula returns a raw ratio"
└── Generate metric lineage graph: which Gold tables feed which KPIs

🧑 MANUAL (SME required):
├── The formula itself — machines can't know what "churn" means to YOUR business
├── Thresholds — what's "good" is a business decision, not a data decision
├── Dimension priorities — which slices matter most for decision-making
└── Regulatory definitions — compliance formulas need human certification
```

---

### Phase 4: Glossary Authoring — "What Do We Call Things?"

**Goal**: Build the definitive business glossary that settles terminology debates forever.

#### The Thought Process

```
🧑 MANUAL — Business Glossary Workshop (1-2 hours)

  "If two analysts give different answers to the same question,
   it's because they define the terms differently."
                                          — the reason glossaries exist

  For each term in the glossary, answer:

  ┌─────────────────────────────────────────────────────────────┐
  │ GLOSSARY ENTRY TEMPLATE                                      │
  │                                                              │
  │ TERM:             [Preferred label — the ONE canonical name] │
  │ DEFINITION:       [1-3 sentences, precise, non-ambiguous]    │
  │ ALSO KNOWN AS:    [Synonyms, abbreviations, legacy names]    │
  │ NOT TO BE CONFUSED WITH: [Similar terms, important dist.]    │
  │ FORMULA (if KPI): [SQL or mathematical expression]           │
  │ OWNER:            [Who to ask if the definition needs to     │
  │                    change]                                   │
  │ SOURCE:           [Regulation, industry standard, or         │
  │                    internally defined]                        │
  │ EXAMPLE:          [Concrete example using real-ish numbers]  │
  └─────────────────────────────────────────────────────────────┘
```

**Glossary example — from our FEMA domain**:

```python
GLOSSARY_ENTRIES = [
    {
        "pref_label": "Loss Ratio",
        "definition": (
            "Ratio of total claims paid to total premiums earned over a "
            "given period, expressed as a percentage. Measures underwriting "
            "profitability: below 100% indicates profitable underwriting."
        ),
        "alt_labels": ["LR", "Claims Ratio", "Loss Experience"],
        "not_to_be_confused_with": ["Combined Ratio", "Expense Ratio"],
        "formula_sql": "SUM(total_claims_paid) / NULLIF(SUM(total_premiums), 0) * 100",
        "owner": "Chief Actuary",
        "source": "NFIP Claims Manual, Section 4.2",
        "example": "Florida 2024: $2.3B claims / $4.1B premiums = 56.1% loss ratio → profitable",
    },
    {
        "pref_label": "Active Policy",
        "definition": (
            "A flood insurance policy whose coverage period includes the "
            "reference date and whose status is not Cancelled, Expired, "
            "or Voided."
        ),
        "alt_labels": ["In-Force Policy", "Live Policy"],
        "not_to_be_confused_with": ["Policy Application", "Policy Quote"],
        "owner": "Underwriting Operations",
        "source": "Internally defined — Policy Admin System business rules",
    },
]
```

**Where catalog imports help**:

| If you have... | You get... | You still need to... |
|---|---|---|
| Collibra Glossary | Term names + definitions + domains + stewards | Verify definitions are current, add "not to be confused with," add formulas |
| Alation Wiki | Detailed field/term descriptions with examples | Standardize to one canonical definition per term |
| Excel glossary | Quick start — parse into structured format | Validate against actual business usage |

#### 🤖 What Phase 4 Automates

```
AUTOMATED:
├── Import from Collibra Business Glossary (REST API)
├── Import from Alation Wiki articles (tagged as "glossary" or "definition")
├── Import from Excel/CSV glossary spreadsheets
├── Glossary completeness check: "Every Gold table column has a glossary entry? Y/N"
├── Glossary uniqueness check: "Two terms with the same label? Flag for merge."
├── Cross-reference: "Glossary term X is referenced in Gold table Y but no metric uses it"
└── Auto-generate alt_labels from existing column aliases, legacy names

🧑 MANUAL (SME required):
├── The precise definition — machines can suggest from catalogs, humans must verify
├── The "NOT TO BE CONFUSED WITH" distinction — this is pure business intuition
├── The concrete example — needs a human who's worked with the data
└── Resolving conflicting definitions from different catalog sources
```

---

### Phase 5: Gold Table Design — "What Aggregations Matter?"

**Goal**: Design the Gold layer — pre-aggregated, query-ready tables that answer the top-10 business questions from Phase 0.

#### The Thought Process

```
For EACH business question from Phase 0:

  "What is the loss ratio by state and flood zone over the last 5 years?"
                    │              │                  │
                    ▼              ▼                  ▼
              DIMENSIONS:      METRIC:           TIME WINDOW:
              state,           loss_ratio        rolling 5 years
              flood_zone       (from Phase 3)    with YoY change

  ┌─────────────────────────────────────────────────────────────┐
  │ GOLD TABLE DESIGN CANVAS                                     │
  │                                                              │
  │ TABLE NAME:     gold_loss_ratio_analysis                     │
  │                                                              │
  │ GRAIN:          One row per (year, state, county, flood_zone)│
  │                                                              │
  │ DIMENSIONS:     year, state, countyCode, ratedFloodZone,     │
  │                 occupancyType, constructionType              │
  │                                                              │
  │ METRICS:        total_premiums, total_claims_paid,           │
  │                 loss_ratio_pct, yoy_change_pct               │
  │                                                              │
  │ SOURCE TABLES:  silver_claims + silver_policies              │
  │                                                              │
  │ JOIN:           policy_id (1:N, can lose a policy but have   │
  │                 multiple claims)                             │
  │                                                              │
  │ REFRESH:        Monthly incremental (new policies + claims)  │
  │                                                              │
  │ SLA:            Available by 2nd business day of month       │
  └─────────────────────────────────────────────────────────────┘
```

**The 8-12 Gold Table Pattern** (applies across domains):

| Table Archetype | What It Answers | Example (Any Domain) |
|---|---|---|
| **Summary** | "What happened, by X and Y?" | Claims by geography + time |
| **Trend** | "How is it changing?" | Monthly severity with YoY |
| **Risk/Anomaly** | "Where should we focus?" | High-risk entities scored 0-100 |
| **Ratio/Efficiency** | "How efficient is X?" | Loss ratio, order fill rate |
| **Coverage/Penetration** | "What's the gap?" | Policies vs eligible properties |
| **Pricing/Adequacy** | "Are we charging right?" | Premium vs expected loss |
| **Hotspot/Concentration** | "What's over-represented?" | Repetitive loss properties |
| **Comparison/Benchmark** | "How does X compare to Y?" | Community vs state average |
| **Profile/Segmentation** | "What does a typical X look like?" | Building risk by type |
| **Composite/Index** | "What's the single number?" | 0-100 composite risk score |

#### 🤖 What Phase 5 Automates

```
AUTOMATED:
├── DDL generation from the Gold Table Design Canvas
├── Lakeflow DP pipeline scaffolding: @dp.materialized_view() stubs
├── JOIN suggestion: "Columns named *_id with matching types across tables"
├── Aggregation pattern detection: "common_filters", "standard_grouping"
├── Auto-compaction + CDC properties applied to all Gold tables
├── Quality expectation stubs: @dp.expect("valid_loss_ratio > 0")
└── Documentation generation: table descriptions from Phase 1 metadata

🧑 MANUAL (SME + Data Engineer):
├── The aggregation logic — which GROUP BY dimensions matter
├── Window function design (YoY change requires LAG with correct partitioning)
├── Edge case handling: "What if a policy has $0 premium?" (NULLIF, filtering)
├── Refresh strategy choice: incremental vs full refresh based on data volume
└── SLA definition — how fresh does each table need to be?
```

---

### Phase 6: Build, Validate & Deploy

**Goal**: Generate the knowledge graph, run SHACL validation, test the Agent, and deploy.

```
🤖 AUTOMATED PIPELINE:

  ┌───────────┐     ┌───────────┐     ┌───────────┐     ┌───────────┐
  │ 1. BUILD  │────▶│2. VALIDATE│────▶│  3. TEST  │────▶│ 4. DEPLOY │
  │           │     │           │     │           │     │           │
  │ Generate  │     │ SHACL     │     │ Agent Q&A │     │ databricks│
  │ RDF graph │     │ shapes    │     │ validation│     │ bundle    │
  │ from code │     │ check     │     │ 150-200   │     │ deploy    │
  │ mappings  │     │ graph     │     │ labeled   │     │           │
  │ + metrics │     │ quality   │     │ Q&A pairs │     │           │
  │ + glossary│     │           │     │           │     │           │
  └───────────┘     └───────────┘     └───────────┘     └───────────┘
       │                 │                 │                 │
       ▼                 ▼                 ▼                 ▼
  builder.py       shacl_shapes.py   evaluate_agent()   databricks.yml
  build_all()      validate()        CLEARS scores      bundle deploy
```

```python
# === End-to-end validation script (Phase 6) ===
from semantic.knowledge_graph_builder import KnowledgeGraphBuilder
from semantic.shacl_shapes import validate_from_sks
from ai_interface.databricks_agent import deploy_agent, evaluate_agent

# 1. Build the knowledge graph
builder = KnowledgeGraphBuilder()
stats = builder.build_all()
assert stats["total_triples"] > 0, "Graph is empty — check code mappings"
print(f"✓ Knowledge graph: {stats['total_triples']} triples, "
      f"{stats['glossary']} terms, {stats['metrics']} KPIs, "
      f"{stats['datasets']} datasets")

# 2. SHACL validation
conforms, report = validate_from_sks(builder.sks)
if not conforms:
    print(f"✗ SHACL validation failed:\n{report}")
else:
    print(f"✓ SHACL validation: all shapes satisfied")

# 3. Agent evaluation (CLEARS — requires 150-200 labeled Q&A pairs)
eval_results = evaluate_agent(
    eval_dataset_path="./tests/domain_eval_questions.jsonl"
)
print(f"✓ CLEARS scores: correctness={eval_results['metrics'].get('correctness', 0):.2f}, "
      f"relevance={eval_results['metrics'].get('relevance_to_query', 0):.2f}, "
      f"safety={eval_results['metrics'].get('safety', 0):.2f}")

# 4. Deploy
deployment = deploy_agent()
print(f"✓ Deployed: {deployment.query_endpoint}")
print(f"\n🎉 Domain onboarded. Agent is live. Ask your first business question.")
```

---

### Automation Spectrum — What's Manual vs Automated

```
FULLY AUTOMATED (🤖🤖🤖)              SEMI-AUTOMATED (🤖🧑)           FULLY MANUAL (🧑🧑🧑)
─────────────────────────            ──────────────────────          ─────────────────────
• Schema inference from              • Collibra/Alation import       • Business question
  source tables                        (auto-pull + SME verify)        prioritization
• Data profiling (null%,             • Code mapping generation       • KPI formula definitions
  distinct count, min/max)             (auto-pull picklists +        • "Good" vs "bad" thresholds
• Pattern detection on                 SME validate meanings)        • Glossary definitions
  coded fields                       • Gold table scaffolding          (the precise wording)
• FK candidate detection               (framework generates          • "Not to be confused with"
• Glossary uniqueness check            stub, engineer fills in         distinctions
• DDL generation                       aggregation)                 • Regulatory compliance
• Lakeflow DP pipeline               • Agent tool registration        certification
  scaffolding                          (auto-register from           • Domain-specific edge cases
• SHACL validation                     agent_tools.py, config        • Conflicting definition
• RDF graph generation                 is per-domain)                  resolution
• Delta table properties             • Metric formula validation     • SLA definition
  (compaction, CDC)                    (syntax check OK, but         • Data source priority
• bundle deploy                        business logic needs SME)       (which source system is
• Inference table setup             • Glossary import from             authoritative)
• MLflow 3 tracing                     catalogs (auto-import,       • SME interview sessions
• CLEARS evaluation scoring            SME validates currency)
```

---

### Decision Tree: "Which Path Should I Take?"

```
                         ┌──────────────────────────────┐
                         │ START: You want to onboard   │
                         │ a new domain.                │
                         └──────────────┬───────────────┘
                                        │
                    ┌───────────────────┼───────────────────────┐
                    ▼                   ▼                        ▼
          ┌───────────────┐   ┌───────────────┐       ┌──────────────────┐
          │ You have a    │   │ You have a    │       │ You have NO      │
          │ DATA CATALOG  │   │ SPREADSHEET-  │       │ METADATA at all  │
          │ (Collibra,    │   │ BASED data    │       │ (raw tables,     │
          │  Alation,     │   │ dictionary    │       │  tribal          │
          │  Atlan, etc.) │   │               │       │  knowledge only) │
          └───────┬───────┘   └───────┬───────┘       └────────┬─────────┘
                  │                   │                         │
                  ▼                   ▼                         ▼
          ┌───────────────┐   ┌───────────────┐       ┌──────────────────┐
          │ FAST PATH     │   │ STANDARD PATH │       │ WORKSHOP PATH    │
          │               │   │               │       │                  │
          │ Phase 1:      │   │ Phase 1:      │       │ Phase 0: Extended│
          │  Auto-import  │   │  Parse Excel  │       │  (4-6 hours of   │
          │  from catalog │   │  + auto-profi │       │   SME workshops) │
          │ Phase 2:      │   │ Phase 2:      │       │ Phase 1: Auto-   │
          │  Auto-gen     │   │  Auto-stub    │       │  profile only    │
          │  code maps    │   │  + SME fill   │       │  (no catalog to  │
          │  from picklist│   │ Phase 3: SME  │       │   import from)   │
          │ Phase 3: SME  │   │  defines KPIs │       │ Phase 2: SME     │
          │  validates    │   │ Phase 4: SME  │       │  authors all     │
          │  imports      │   │  authors      │       │  code mappings   │
          │               │   │  glossary     │       │ Phase 3-5: Full  │
          │ ⏱ ~2-3 days   │   │               │       │  manual authoring│
          │  (mostly      │   │ ⏱ ~1 week     │       │                  │
          │   automated)  │   │  (mixed)      │       │ ⏱ ~2-3 weeks     │
          └───────────────┘   └───────────────┘       │  (SME-intensive) │
                                                      └──────────────────┘
```

---

### Summary: What Changes Per Domain

| File | What You Replace | Effort | Automation Level |
|---|---|---|---|
| `config/code_mappings.py` | Domain code dictionaries (FEMA zones → your codes) | 1-3 days | 📋 Semi-auto (import picklists + SME fill gaps) |
| `semantic/knowledge_graph_builder.py` — `METRICS_CATALOG` | 8-15 KPIs with SQL formulas | 2-5 days | 🧑 Manual (formulas need SME) |
| `semantic/knowledge_graph_builder.py` — `GLOSSARY_ENTRIES` | 15-30 business terms with definitions | 1-3 days | 📋 Semi-auto (import from catalog + SME verify) |
| `semantic/knowledge_graph_builder.py` — `GOLD_TABLE_CATALOG` | 8-12 Gold table descriptions | 0.5 day | 🤖 Auto-generated from Gold table schemas |
| `gold/dlt_gold_pipeline.py` | Gold table query logic (reference implementation) | 1-2 days | 🤖 Auto-generated by `gold_generator.py`; manual only for domain-specific refinements |
| `gold/gold_generator.py` | Auto-generates Gold table configs from semantic layer | 0 days | 🤖 Fully automated — reads metric formulas + Silver schemas |
| `ai_interface/databricks_agent.py` — `AGENT_SYSTEM_PROMPT` | Table list + KPI list in prompt | 0.5 day | 🤖 Auto-generated from `get_semantic_context()` |
| **Everything else** | **UNCHANGED** | 0 | N/A |

**Files you never touch**: `maplib_engine.py`, `sparql_queries.py`, `shacl_shapes.py`, `agent_tools.py`, `gold_generation_tools.py`, `gold_generator.py`, `iri_minting.py`, `quality_engine.py`, `fema_api_client.py` (replace with your source), `settings.py` (configure, don't modify).

> **💡 Pro tip**: Start with the **Fast Path** even if you don't have a catalog. Run the profiling tools on your source data first — they'll surface code fields, patterns, and missing descriptions automatically. That 30-minute automated profile run saves 2-3 hours of manual column-by-column inspection.

---

## Running Tests

```bash
# All tests (239 tests, 100% pass rate)
pytest tests/ -v

# Specific test files
pytest tests/test_semantic_maplib.py -v    # Core engine (38 tests)
pytest tests/test_semantic_sparql.py -v    # SPARQL queries (25 tests)
pytest tests/test_agent_tools.py -v         # Agent tools (29 tests)
pytest tests/test_gold_generator.py -v     # 🆕 Gold auto-generation + IRI + vectors (30 tests)

# New module tests (June 2026)
pytest tests/test_gold_generator.py::TestGoldConfigGenerator -v   # Gold auto-generation
pytest tests/test_gold_generator.py::TestIRIMinter -v              # IRI minting
pytest tests/test_gold_generator.py::TestVectorEmbeddings -v      # Vector search

# With coverage
pytest tests/ --cov=semantic --cov=ai_interface --cov=gold --cov-report=html
```

**Test coverage**:
- Template registration and validation
- DataFrame -> RDF mapping (correct triple counts)
- SPARQL SELECT, query_one, query_list, ASK conversions
- Turtle, JSON-LD, NTriples, Parquet export
- Knowledge graph builder (full build, validation, export)
- All 13 agent tools (glossary, metrics, codes, joins, validation, Gold generation)
- Performance benchmarks (< 5s for 1000 concepts)

---

## Glossary & Abbreviations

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
