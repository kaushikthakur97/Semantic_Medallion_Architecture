# 🏛️ Semantic Medallion Architecture

## The Industry's First W3C Semantic Web-Native Data Lakehouse for Insurance Analytics

[![Architecture](https://img.shields.io/badge/Architecture-Semantic%20Medallion-blue)](https://semanticmedallion.dev)
[![W3C Standards](https://img.shields.io/badge/W3C-RDF%20%7C%20DCAT%20%7C%20SKOS%20%7C%20OTTR-green)](https://www.w3.org/standards/semanticweb/)
[![Platform](https://img.shields.io/badge/Platform-Databricks%20%7C%20Delta%20Lake-orange)](https://databricks.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://python.org)
[![License](https://img.shields.io/badge/License-Proprietary-red)]()

---

## 🎯 What Problem Does This Solve?

**The Data-Business Semantic Gap.**

Every enterprise has the same problem: data engineers build pipelines (Bronze → Silver → Gold), and business users get tables with names like `amountPaidOnBuildingClaim` and values like `occupancyType=4`. When a business executive asks "Show me our loss ratio for coastal flood zones in Florida," they wait weeks for a data analyst to translate that question into SQL.

**Traditional approaches fail because:**

| Approach | Why It Fails |
|---|---|
| **Raw Text-to-SQL** | LLM generates SQL from table schemas alone — hallucinates joins, misinterprets codes, invents metrics |
| **Traditional Medallion** | Delivers clean Gold tables but zero business context — `occupancyType=4` means nothing to a business user |
| **BI Semantic Layers** | Locked inside proprietary tools (Power BI, Tableau) — can't be queried by AI agents |
| **Data Catalogs** | Descriptive but passive — a human reads them; an AI can't query them programmatically |

**The Semantic Medallion Architecture solves this by making the semantic layer a first-class, machine-readable, AI-queryable knowledge graph built on W3C Semantic Web standards.**

> A business user asks: *"Show me the loss ratio by state for coastal flood zones in 2024."*
>
> Within seconds, the AI:
> 1. Looks up "loss ratio" → finds the metric definition with formula `SUM(claims) / SUM(coverage)` ✅
> 2. Looks up "coastal flood zones" → finds VE, V1-V30 codes via SKOS concept hierarchy ✅
> 3. Validates the join path from claims to policies via defined relationship ✅
> 4. Generates correct, validated SQL using business-approved column aliases ✅
> 5. Returns results with auto-recommended bar chart visualization ✅
>
> **No data analyst needed. No hallucinated SQL. No misinterpreted codes.**

---

## 🏗️ Why This Is Industry-First

The Semantic Medallion Architecture is the **first data architecture to bridge five worlds** that have historically been separate:

```
┌──────────────────────────────────────────────────────────────────┐
│                    SEMANTIC MEDALLION ARCHITECTURE                │
│                                                                  │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐   │
│  │  DATA    │    │ SEMANTIC │    │   W3C    │    │    AI    │   │
│  │LAKEHOUSE │ ←→ │  LAYER   │ ←→ │STANDARDS │ ←→ │  AGENTS  │   │
│  │(Delta)   │    │ (Curated)│    │(RDF/DCAT)│    │ (LLM/NL) │   │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘   │
│       ↑               ↑               ↑               ↑         │
│  Bronze→Silver    SME-Authored    Machine-Readable  Natural      │
│  →Gold Pipeline   Business        Knowledge         Language     │
│                    Definitions     Graph             → SQL        │
└──────────────────────────────────────────────────────────────────┘
```

### Novel Contributions:

1. **W3C Semantic Web Standards in the Data Lakehouse**: We are the first to integrate RDF, DCAT, SKOS, OTTR, OWL, and PROV standards directly into a Databricks/Delta Lake medallion pipeline. Every business term has a globally unique IRI. Every Gold table is a DCAT Dataset. Every code value is a SKOS Concept.

2. **OTTR Templates for Metric Governance**: We use W3C OTTR (Reasonable Ontology Templates) to define reusable patterns for business metrics. A "Loss Ratio" isn't just a SQL string — it's an ontology template that guarantees every instantiation follows the same structure, dimensions, and aggregation method.

3. **SME-Curated, Not Auto-Generated**: Unlike "AI data catalogs" that auto-generate descriptions from column names, our Semantic Layer is **authored by business domain experts** with full provenance tracking (who defined it, when, from what source). Source system metadata (FEMA field descriptions) serves as bootstrap material — SMEs approve, edit, or reject each entry.

4. **AI-Native Architecture**: The semantic layer is purpose-built for LLM context injection. The Semantic Context Provider compresses the knowledge graph into ~2K-4K tokens of dense, relevant business context — giving the LLM everything it needs to generate correct SQL without hallucination.

5. **Insurance Domain Depth**: The first architecture with pre-built insurance KPIs (Loss Ratio, Claims Frequency, Premium Adequacy, Repetitive Loss Ratio), flood zone risk hierarchies, and CRS classification taxonomies — all expressed as formal semantic web entities.

---

## 📐 Architecture Layers

```
USER: "Show me loss ratios by state for coastal flood zones in 2024"
  │
  ▼
┌─────────────────────────────────────────────────────────┐
│  LAYER 5: AI QUERY INTERFACE                             │
│  ┌──────────────────────────────────────────────────┐   │
│  │ NL Question → Semantic Context Retrieval →        │   │
│  │ LLM SQL Generation → Query Validation → Execution │   │
│  └──────────────────────────────────────────────────┘   │
│  Technologies: Claude API, LangChain, Custom Validator  │
├─────────────────────────────────────────────────────────┤
│  LAYER 4: SEMANTIC LAYER — "The Crown Jewel"            │
│  ┌──────────────────────────────────────────────────┐   │
│  │ • Business Glossary (SKOS Concepts with IRIs)     │   │
│  │ • Metric Definitions (sm:Metrical with formulas)  │   │
│  │ • Entity Relationships (join paths, cardinality)  │   │
│  │ • DCAT Dataset Catalog (Gold tables as products)  │   │
│  │ • SKOS Code Schemes (flood zones, occupancy, CRS) │   │
│  │ • OTTR Templates (reusable ontology patterns)     │   │
│  │ • Business Documents (NFIP Manual, CRS Guide)     │   │
│  │ • RDF Knowledge Graph (910+ triples)              │   │
│  └──────────────────────────────────────────────────┘   │
│  Standards: RDF, RDFS, OWL, DCAT, SKOS, OTTR, PROV      │
│  IRI Base: https://semanticmedallion.dev/                │
├─────────────────────────────────────────────────────────┤
│  LAYER 3: GOLD LAYER — Business Aggregates              │
│  ┌──────────────────────────────────────────────────┐   │
│  │ gold_claim_summary          gold_loss_ratio_analysis│
│  │ gold_flood_risk_by_zone     gold_repetitive_loss   │
│  │ gold_community_risk_index   gold_severity_trends   │
│  │ gold_building_risk_profile  gold_policy_penetration│
│  │ gold_premium_adequacy       gold_hotspots          │
│  └──────────────────────────────────────────────────┘   │
│  Computed: Loss Ratio, Claims Frequency, Risk Scores     │
├─────────────────────────────────────────────────────────┤
│  LAYER 2: SILVER LAYER — Cleaned & Validated            │
│  ┌──────────────────────────────────────────────────┐   │
│  │ • Type casting (metadata-driven)                  │   │
│  │ • Deduplication (natural business keys)           │   │
│  │ • Domain validation (SKOS code sets)              │   │
│  │ • Range validation (business logic bounds)        │   │
│  │ • NULL categorization (not reported vs missing)   │   │
│  │ • Quarantine (bad records never dropped)          │   │
│  └──────────────────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────┤
│  LAYER 1: BRONZE LAYER — Raw Data + Metadata            │
│  ┌──────────────────────────────────────────────────┐   │
│  │ Stream A: Data Tables                             │   │
│  │   bronze_nfip_claims, bronze_nfip_policies         │   │
│  │   bronze_nfip_multiple_loss, bronze_nfip_communities│
│  │                                                   │   │
│  │ Stream B: Field Metadata                          │   │
│  │   bronze_field_metadata (Name, Title, Type,        │   │
│  │   Description, IsSearchable from FEMA API)         │   │
│  │                                                   │   │
│  │ Stream C: Business Documents                       │   │
│  │   NFIP Manual, CRS Guide, Insurance Standards      │   │
│  └──────────────────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────┤
│  SOURCES: FEMA OpenFEMA API                              │
│  • FimaNfipClaims (2M+ records, 40+ fields)              │
│  • FimaNfipPolicies (5M+ records, 30+ fields)            │
│  • NfipMultipleLossProperties (150K+ records)            │
│  • NfipCommunityStatusBook (22K+ communities)            │
└─────────────────────────────────────────────────────────┘
```

---

## 🔬 W3C Semantic Web Standards — Explained

### RDF (Resource Description Framework)

**What it is**: RDF is the W3C's foundational standard for representing information as **triples**: (subject, predicate, object). Think of it as "sentences for machines."

**How we use it**: Every entity in our semantic layer is an RDF resource. Our Knowledge Graph contains 910+ triples like:

```turtle
@prefix sm-g: <https://semanticmedallion.dev/glossary/> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix dct:  <http://purl.org/dc/terms/> .

sm-g:fimanfipclaims/amountPaidOnBuildingClaim
    rdf:type skos:Concept ;
    skos:prefLabel "Building Claim Payout" ;
    skos:definition "Dollar amount paid to policyholder for structural damage. Negative values indicate re-issued checks." ;
    dct:type "decimal(18,2)" ;
    dct:subject "Financial — Claims" ;
    prov:wasAttributedTo "mailto:jane.smith@insuranceco.com" ;
    dct:source "FEMA OpenFEMA — FimaNfipClaims" .
```

**Why it matters**: An AI agent doesn't "read documentation." It queries the RDF graph programmatically to understand what every field means, what metrics use it, and how to join tables. RDF is machine-readable by design.

---

### IRI (Internationalized Resource Identifiers)

**What it is**: IRIs are globally unique identifiers for resources, extending URIs to support Unicode characters. They are the foundation of Linked Data.

**How we use it**: Every entity in our architecture has a unique, dereferenceable IRI:

| Resource Type | IRI Pattern | Example |
|---|---|---|
| Glossary Entry | `sm-g:{dataset}/{field}` | `sm-g:fimanfipclaims/ratedFloodZone` |
| Metric Definition | `sm-m:{metric_name}` | `sm-m:loss_ratio` |
| Entity Relationship | `sm-r:{relationship}` | `sm-r:claims_to_policies` |
| DCAT Dataset | `sm-d:{dataset_name}` | `sm-d:gold_claim_summary` |
| SKOS Code Concept | `sm-c:{scheme}/{code}` | `sm-c:ratedFloodZone/VE` |
| OTTR Template | `sm-ottr:{template}` | `sm-ottr:GlossaryEntry` |

**Why it matters**: IRIs prevent naming collisions and enable cross-organization semantic interoperability. Another insurance firm can reference `sm-m:loss_ratio` as an industry-standard metric definition, regardless of their internal naming conventions.

---

### DCAT (Data Catalog Vocabulary)

**What it is**: DCAT is a W3C standard for describing data catalogs — datasets, their metadata, and their relationships. Used by data.gov, European Data Portal, and now our Semantic Medallion.

**How we use it**: Every Gold table is described as a `dcat:Dataset` with full Dublin Core metadata:

```turtle
sm-d:gold_loss_ratio_analysis
    rdf:type dcat:Dataset ;
    dct:title "Loss Ratio Analysis by Segment" ;
    dct:description "Profitability metrics segmented by state, flood zone, occupancy type, and time period." ;
    dct:accrualPeriodicity "R/P1M" ;
    dcat:theme "Insurance — Flood Risk Analytics" ;
    dct:publisher "Semantic Medallion Architecture" ;
    dcat:dataset sm-g:fimanfipclaims/loss_ratio .
```

**Why it matters**: DCAT makes our Gold tables discoverable as standard data products. Any DCAT-compliant tool (data portals, catalog browsers, AI agents) can automatically discover and understand our datasets.

---

### SKOS (Simple Knowledge Organization System)

**What it is**: SKOS is a W3C standard for representing thesauri, taxonomies, classification schemes, and controlled vocabularies as RDF. It's the standard for "codes with meanings."

**How we use it**: Every coded field in the NFIP data becomes a SKOS ConceptScheme:

```turtle
sm-c:schemes/ratedFloodZone rdf:type skos:ConceptScheme ;
    skos:prefLabel "NFIP Flood Zone Classification" .

sm-c:ratedFloodZone/VE rdf:type skos:Concept ;
    skos:prefLabel "Coastal High Hazard — Velocity Zone" ;
    skos:definition "Coastal areas with velocity hazard (wave action). 1% annual chance flood." ;
    skos:inScheme sm-c:schemes/ratedFloodZone ;
    skos:broader sm-c:ratedFloodZone/HighRisk ;
    sm:riskScore "100"^^xsd:integer .
```

**Why it matters**: SKOS transforms cryptic codes into machine-readable taxonomies. When a user asks about "high-risk coastal zones," the AI queries the SKOS hierarchy to find VE, V1-V30 — not through fuzzy matching, but through formal `skos:broader` relationships. This eliminates the #1 cause of Text-to-SQL hallucination: misinterpreting coded values.

---

### OTTR (Reasonable Ontology Templates)

**What it is**: OTTR is a W3C standard for templating RDF patterns. Think of it as "functions that generate ontology fragments." A template defines a parameterized pattern; instantiating it with values produces consistent RDF triples.

**How we use it**: We define OTTR templates for all recurring semantic patterns:

```
Template: GlossaryEntry
Parameters: [dataset, field_name, business_term, definition, field_type, category]
Pattern:
  {iri} rdf:type skos:Concept
  {iri} skos:prefLabel "{business_term}"
  {iri} skos:definition "{definition}"
  {iri} dct:type "{field_type}"
  {iri} dct:subject "{category}"

Instantiate with:
  dataset="fimanfipclaims"
  field_name="amountPaidOnBuildingClaim"
  business_term="Building Claim Payout"
  definition="Dollar amount paid..."
  field_type="decimal(18,2)"
  category="Financial — Claims"

→ Produces 5 consistent RDF triples
```

**Why it matters**: Without OTTR, each glossary entry is hand-crafted (inconsistent, error-prone). With OTTR, we define the pattern ONCE, and every entry follows the same structure. This guarantees consistency across hundreds of glossary entries and enables automated validation (is every entry a skos:Concept? Does every metric have skos:definition?).

Our 5 standard OTTR templates:
1. **GlossaryEntry** — Business glossary term pattern
2. **MetricDefinition** — KPI definition pattern
3. **DCATDataset** — Dataset catalog entry pattern
4. **CodeConcept** — SKOS controlled vocabulary pattern
5. **EntityRelationship** — Table join path pattern

---

### OWL (Web Ontology Language)

**What it is**: OWL is a W3C standard for defining formal, logically rigorous relationships between concepts — subclass hierarchies, equivalences, inverses, and restrictions.

**How we use it**: We define formal insurance-domain ontology relationships:

```turtle
sm:CoastalFloodZone rdfs:subClassOf sm:HighRiskFloodZone ;
    owl:equivalentClass [
        owl:unionOf (sm-c:ratedFloodZone/VE sm-c:ratedFloodZone/V sm-c:ratedFloodZone/V1)
    ] .

sm:loss_ratio owl:equivalentClass sm:claims_to_coverage_ratio .
```

**Why it matters**: OWL enables logical reasoning over the knowledge graph. An AI agent can infer that a query about "coastal flood zones" should include VE, V, V1-V30 without being explicitly told — the ontology defines this relationship formally.

---

### PROV (Provenance Ontology)

**What it is**: PROV is a W3C standard for tracking the origin, ownership, and transformation history of data — who created it, when, from what source, and what changes were made.

**How we use it**: Every glossary entry and metric definition carries full provenance:

```turtle
sm-g:fimanfipclaims/amountPaidOnBuildingClaim
    prov:wasAttributedTo "mailto:jane.smith@insuranceco.com" ;
    prov:generatedAtTime "2026-06-10T14:30:00Z" ;
    prov:wasDerivedFrom <https://www.fema.gov/api/open/v2/FimaNfipClaims> ;
    dct:source "FEMA OpenFEMA — FimaNfipClaims data dictionary" ;
    sm:approvalStatus "approved" .
```

**Why it matters**: In regulated industries like insurance, you must be able to trace every business definition to its source. When a regulator asks "How do you define Loss Ratio, and who approved that definition?", PROV provides the answer.

---

## 📊 Insurance Domain KPIs (Pre-Built)

| KPI | Formula | Business Meaning |
|---|---|---|
| **Loss Ratio** | `SUM(Claims Paid) / SUM(Coverage) × 100` | Primary profitability measure. 60-70% is healthy for flood insurance. |
| **Claims Frequency** | `COUNT(Claims) / COUNT(Policies in Force)` | How often claims occur. Spikes indicate emerging risk. |
| **Average Severity** | `AVG(Building + Contents + ICC Payout)` | Average cost per claim. Rising trends signal inflation or worsening floods. |
| **Repetitive Loss Ratio** | `Properties with ≥2 Claims / All Claimed Properties` | Concentration of risk in repeat-loss properties. High RL Ratio = systemic issue. |
| **Composite Risk Score** | `0.40×ZoneRisk + 0.30×Elevation + 0.20×History + 0.10×Mitigation` | 0-100 property-level risk score. >70 = High Risk, >85 = Extreme Risk. |
| **Policy Penetration Rate** | `Policies in Force / Estimated Insurable Properties` | Coverage gaps. Low penetration in high-risk zones = protection gap. |
| **Premium Adequacy Ratio** | `Premium Collected / Claims Paid` | Are premiums covering losses? <1.0 = unprofitable book. |

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- Git
- Databricks workspace (Free Edition or higher) with PAT token
- (Optional) Anthropic API key for AI Query Engine

### Installation

```bash
# Clone the repository
git clone <repo-url>
cd Databricks_Semantic_Medallion_Architecture

# Create virtual environment
python -m venv venv
source venv/Scripts/activate  # Windows
# source venv/bin/activate     # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Configure credentials
# Create .env file with:
#   Line 1: Databricks workspace URL
#   Line 2: Databricks PAT token
```

### Pipeline Execution

```bash
# Full pipeline run (all layers)
python -m orchestration.pipeline_runner --mode full

# Incremental refresh (since last run)
python -m orchestration.pipeline_runner --mode incremental

# Resume from a specific layer after failure
python -m orchestration.pipeline_runner --from gold_loss_ratio

# Check metadata drift only
python -m orchestration.pipeline_runner --check-drift

# View last pipeline status
python -m orchestration.pipeline_runner --status
```

### Individual Layer Execution

```bash
# Bronze: Ingest field metadata from FEMA
python -m bronze.00_fetch_field_metadata

# Bronze: Test FEMA API connection
python -m bronze.fema_api_client

# Silver: Run quality engine demo
python -m silver.quality_engine

# Gold: Run risk scoring demo
python -m gold.risk_scoring_engine

# Gold: Run loss ratio analysis
python -m gold.loss_ratio_analysis

# Gold: Run claim summary
python -m gold.claim_summary

# Semantic: Build knowledge graph with RDF/DCAT/SKOS/OTTR
python -m semantic.semantic_web_catalog

# Semantic: Download & parse business documents
python -m semantic.business_docs_ingestion

# AI: Test natural language → SQL engine
python -m ai_interface.query_engine

# Spark: Test SparkSession + Delta Lake setup
python -m spark.spark_manager

# Run all tests (116 tests, all layers)
python -m pytest tests/ -v
```

### AI Query Examples

```python
from ai_interface.query_engine import NaturalLanguageQueryEngine

engine = NaturalLanguageQueryEngine()

# Ask business questions in natural language
result = engine.generate_sql(
    "Show me the loss ratio by state for coastal flood zones in 2024"
)

print(result["generated_sql"])
# → SELECT state, SUM(...) / NULLIF(SUM(...), 0) AS loss_ratio
#   FROM gold_claim_summary
#   WHERE ratedFloodZone IN ('VE','V','V1','V2','V30')
#     AND YEAR(dateOfLoss) = 2024
#   GROUP BY state ORDER BY loss_ratio DESC

print(result["suggested_visualization"])
# → 📊 Horizontal Bar Chart — best for comparing ranked categories
```

---

## 📁 Project Structure

```
semantic_medallion/
├── config/
│   ├── settings.py                # Central configuration (Databricks, FEMA API, IRIs, Spark)
│   └── code_mappings.py            # NFIP domain code → business description dictionaries
│
├── bronze/
│   ├── 00_fetch_field_metadata.py  # ★ FEMA field metadata ingestion (Name, Title, Type, Desc)
│   └── fema_api_client.py          # Generic FEMA API client with pagination & retry
│
├── silver/
│   └── quality_engine.py           # Metadata-driven cleaning, validation, quarantine
│
├── gold/
│   ├── claim_summary.py            # Claims aggregation by state/zone/year/month
│   ├── loss_ratio_analysis.py      # Loss Ratio = Claims Paid / Coverage per segment
│   ├── flood_risk_by_zone.py       # Risk stratification with zone labels & risk levels
│   ├── repetitive_loss_hotspots.py # RL/SRL geographic clustering
│   ├── community_risk_index.py     # Composite community risk scoring
│   ├── severity_trends.py          # YoY severity change with LAG window function
│   ├── building_risk_profile.py    # Risk by occupancy/basement/floors
│   ├── policy_penetration.py       # Coverage gap analysis
│   ├── premium_adequacy.py         # Premium/Claims ratio with pricing status
│   └── risk_scoring_engine.py      # Composite risk scoring (Zone + Elevation + Loss + CRS)
│
├── semantic/
│   ├── semantic_web_catalog.py     # RDF Knowledge Graph, SKOS, DCAT, OTTR, IRI generator
│   └── business_docs_ingestion.py  # NFIP Manual, CRS Guide, industry standards parser
│
├── ai_interface/
│   └── query_engine.py             # NL → SQL engine (Claude API + template fallback)
│
├── orchestration/
│   └── pipeline_runner.py          # End-to-end pipeline, checkpointing, metadata drift detection
│
├── spark/
│   └── spark_manager.py            # SparkSession manager with Delta Lake, Unity Catalog
│
├── databricks/
│   ├── notebooks/
│   │   └── 00_setup_unity_catalog.py   # UC catalog/schema/table creation & permissions
│   └── workflows/
│       └── semantic_medallion_workflow.json  # 8-task Databricks Workflow DAG
│
├── tests/
│   ├── test_bronze_ingestion.py     # 15 tests — FemaAPIClient
│   ├── test_silver_quality.py       # 27 tests — TypeCaster, Validators, Pipeline
│   ├── test_gold_metrics.py         # 21 tests — RiskScoringEngine, RiskBands, KPIs
│   └── test_semantic_layer.py       # 53 tests — RDF, SKOS, DCAT, OTTR, IRI, KnowledgeGraph
│
├── logging_config.py                # JSON-structured logging with layer routing & correlation IDs
├── requirements.txt
└── README.md                        # This file
```

---

## 🧪 Test Suite

The project includes **116 tests** across all layers, covering data ingestion, quality validation, risk scoring, and the semantic knowledge graph.

```bash
# Run all tests
python -m pytest tests/ -v

# Run specific layer tests
python -m pytest tests/test_bronze_ingestion.py -v   # 15 tests — FEMA API client
python -m pytest tests/test_silver_quality.py -v      # 27 tests — Quality engine
python -m pytest tests/test_gold_metrics.py -v         # 21 tests — Risk scoring & KPIs
python -m pytest tests/test_semantic_layer.py -v       # 53 tests — RDF, SKOS, DCAT, OTTR
```

| Layer | Tests | Coverage |
|---|---|---|
| Bronze | 15 | FemaAPIClient: pagination, retry, batch ingestion |
| Silver | 27 | TypeCaster, DomainValidator, RangeValidator, NullCategorizer, Deduplicator, Pipeline |
| Gold | 21 | RiskBand classification, RiskScoringEngine, property & portfolio assessment |
| Semantic | 53 | IRIGenerator, Triple, KnowledgeGraph, OTTRTemplate, SemanticCatalogBuilder |

---

## ☁️ Databricks Deployment

### Unity Catalog Setup

The [Unity Catalog setup notebook](databricks/notebooks/00_setup_unity_catalog.py) creates the full catalog structure:

- **Catalog**: `semantic_medallion`
- **Schemas**: `bronze`, `silver`, `gold`, `semantic`
- **Tables**: 2 Bronze (claims, policies), 2 Silver quarantine, 10 Gold, 6 Semantic
- **Permissions**: Schema-level grants with validation steps

```bash
# Import into your Databricks workspace and run as a notebook
```

### Databricks Workflow

The [workflow definition](databricks/workflows/semantic_medallion_workflow.json) defines an 8-task DAG:

```
metadata_check → bronze_data + bronze_metadata → silver_quality
    → gold_aggregations → semantic_layer → ai_context → quality_report
```

- **Schedule**: Monthly (1st of month, 6AM ET)
- **Configurable parameters**: API URL, page size, catalog name, AI model

---

## 🔒 Edge Cases Handled

| Category | Edge Case | Solution |
|---|---|---|
| **Data Quality** | Negative claim amounts | Flagged as re-issued checks (not errors), per FEMA documentation |
| **Data Quality** | `elevationDifference=9999` | Mapped to "Not Reported" via NULL categorizer |
| **Data Quality** | Duplicate records | Natural business key dedup in Silver layer |
| **Schema Evolution** | FEMA adds/removes fields | Metadata drift detector alerts; Bronze schema-on-read preserves history |
| **Business Logic** | Two SMEs disagree on "Loss Ratio" formula | Metric versioning; dashboards choose their metric version |
| **Business Logic** | Multi-jurisdiction definitions | Glossary supports jurisdiction-scoped entries |
| **AI Safety** | LLM invents a column name | Query validator rejects non-existent references |
| **AI Safety** | LLM uses wrong join | Only joins defined in `semantic_relationships` are valid |
| **AI Safety** | PII exposure in generated SQL | Validator blocks PII column references in SELECT |
| **Operational** | Pipeline fails mid-run | Layer-level checkpointing; resume from last successful layer |
| **Operational** | FEMA API rate limiting | Exponential backoff with configurable retry |
| **Operational** | Concurrent reads/writes | Delta Lake ACID transactions |
| **Operational** | Pipeline observability | JSON-structured logging with layer routing & correlation IDs |
| **Operational** | Local vs Databricks runtime | Auto-detecting SparkSession manager with Delta Lake extensions |

---

## 🎓 Why This Architecture Works Anywhere

While this implementation uses FEMA NFIP flood insurance data on Databricks, the **Semantic Medallion Architecture is domain-agnostic and platform-agnostic**:

| Component | Databricks | Snowflake | Fabric | Any Lakehouse |
|---|---|---|---|---|
| Bronze/Silver/Gold | Delta Lake | Snowflake Tables | OneLake | Apache Iceberg/Hudi |
| Semantic Layer (RDF) | Unity Catalog | Snowflake Horizon | Purview | DataHub/Atlan |
| AI Query Interface | AI/BI Genie | Cortex Analyst | Copilot | LangChain + LLM |
| W3C Standards | ✓ | ✓ | ✓ | ✓ |

**To adapt this for your industry:**
1. Replace FEMA API with your data sources
2. Replace NFIP code mappings with your domain's codes (ICD-10 for healthcare, NAICS for manufacturing, etc.)
3. Replace insurance KPIs with your industry's KPIs
4. The RDF/DCAT/SKOS/OTTR layer stays the same — it's the W3C standards that make this portable

---

## 🤝 Contributing

This is a proprietary solution architecture. All contributions require:
- All 116 tests passing (`python -m pytest tests/ -v`)
- New Gold modules must include a `compute()` function with standard signature
- New fields must have corresponding glossary entries in the Semantic Layer
- Pipeline runner handlers must call real modules (no simulated/hardcoded logic)

For implementation in your organization, contact the Semantic Medallion team.

---

## 📄 License

Proprietary. All rights reserved.

---

## 🏆 Key Differentiators Summary

| Feature | Traditional Medallion | Traditional Data Catalog | **Semantic Medallion** |
|---|---|---|---|
| Data Pipeline | ✅ Bronze→Silver→Gold | ❌ | ✅ Bronze→Silver→Gold |
| Business Glossary | ❌ | ✅ (passive docs) | ✅ (active knowledge graph) |
| Machine-Readable Semantics | ❌ | ❌ | ✅ RDF/SKOS/OWL |
| W3C Standards Compliance | ❌ | ❌ | ✅ DCAT/OTTR/PROV |
| AI-Queryable by Design | ❌ | ❌ | ✅ LLM context injection |
| Metric Governance | ❌ | ❌ | ✅ OTTR templates + versioning |
| Code Value Meanings | ❌ | ❌ | ✅ SKOS ConceptSchemes |
| Data Lineage (PROV) | ❌ | ⚠️ Limited | ✅ Full provenance triples |
| SME Curation Workflow | ❌ | ❌ | ✅ Review/approve/reject queue |
| Insurance Domain KPIs | ❌ | ❌ | ✅ Pre-built 7 KPIs |
| Spark/Delta Lake Support | ⚠️ Partial | ❌ | ✅ Auto-detecting SparkSession + MERGE/OPTIMIZE/VACUUM |
| Structured Logging | ❌ | ❌ | ✅ JSON-structured with layer routing & correlation IDs |
| Comprehensive Test Suite | ❌ | ❌ | ✅ 116 tests across all 4 layers |

---

**Built with Semantic Web Standards by the Semantic Medallion Architecture Team.**

*Data meaning flows top-down. Data quality flows bottom-up. The Semantic Medallion bridges both.*
