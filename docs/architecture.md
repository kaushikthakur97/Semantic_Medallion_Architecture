# Semantic Medallion Architecture — Technical Reference

## 1. Architecture Philosophy

The Semantic Medallion Architecture bridges two worlds that have historically been separate:

- **Bottom-Up (Data Engineering)**: Bronze -> Silver -> Gold pipeline. Data flows UP through progressive refinement. Each layer adds structure, quality, and aggregation.

- **Top-Down (Business Semantics)**: Business meaning flows DOWN. SMEs define what "Loss Ratio" means. That definition is applied to the Gold tables. The AI queries the definition, not raw column names.

The result: a business user asks a question in English. The AI looks up the business definition. It generates correct SQL using business-approved formulas. No hallucination. No misinterpretation.

## 2. W3C Semantic Web Standards Integration

### RDF (Resource Description Framework)
- **Standard**: W3C Recommendation since 1999 (updated 2014)
- **Usage in SM**: Every glossary entry, metric, relationship, and dataset is an RDF resource with a unique IRI
- **Serialization**: Turtle (.ttl) and JSON-LD (.jsonld)

### DCAT (Data Catalog Vocabulary)
- **Standard**: W3C Recommendation since 2014 (DCAT 3.0 in 2024)
- **Usage in SM**: Each Gold table is a `dcat:Dataset` with Dublin Core metadata
- **Benefit**: Gold tables are discoverable as standard data products

### SKOS (Simple Knowledge Organization System)
- **Standard**: W3C Recommendation since 2009
- **Usage in SM**: All NFIP code values (flood zones, occupancy types, CRS classes) are `skos:Concept` entries in `skos:ConceptScheme` vocabularies
- **Benefit**: AI can navigate code hierarchies (e.g., "coastal flood zones" = VE, V1-V30 via `skos:broader`)

### OTTR (Reasonable Ontology Templates)
- **Standard**: W3C Community Group specification
- **Usage in SM**: 5 OTTR templates define patterns for glossary entries, metrics, datasets, codes, and relationships
- **Benefit**: Consistent, validatable RDF generation — every entry follows the same structure

### PROV (Provenance Ontology)
- **Standard**: W3C Recommendation since 2013
- **Usage in SM**: Every semantic entity tracks who created it, when, and from what source
- **Benefit**: Regulatory compliance — every business definition is traceable to its origin

## 3. Layer Specifications

### Bronze Layer
- **Files**: `bronze/00_fetch_field_metadata.py`, `bronze/fema_api_client.py`
- **Tables**: bronze_nfip_claims, bronze_nfip_policies, bronze_nfip_multiple_loss, bronze_nfip_communities, bronze_field_metadata
- **Key Operations**: API pagination, exponential backoff, checkpointing, response hashing

### Silver Layer
- **Files**: `silver/quality_engine.py`
- **Tables**: silver_claims, silver_policies, silver_properties, silver_communities, silver_quarantine_*
- **Key Operations**: Type casting, dedup by natural key, domain validation, range validation, NULL categorization

### Gold Layer
- **Files**: `gold/risk_scoring_engine.py`
- **Tables**: 10 Gold tables (claim_summary, flood_risk, loss_ratio, repetitive_loss, community_risk, severity_trends, building_risk, policy_penetration, premium_adequacy, risk_scoring)
- **Key Operations**: KPI computation, risk scoring, time-series aggregation

### Semantic Layer
- **Files**: `semantic/semantic_web_catalog.py`
- **Tables**: semantic_glossary, semantic_metrics, semantic_relationships, semantic_datasets, semantic_code_schemes
- **Key Operations**: IRI generation, RDF triple creation, SKOS vocabulary building, DCAT cataloging, OTTR template instantiation

### AI Interface
- **Files**: `ai_interface/query_engine.py`
- **Components**: SemanticContextProvider, QueryValidator, NaturalLanguageQueryEngine
- **Key Operations**: Context injection, LLM prompt building, SQL validation, visualization recommendation

## 4. Data Lineage

```
FEMA OpenFEMA API
  -> Bronze (raw JSON, append-only, _ingestion_timestamp tracking)
    -> Silver (cleaned, typed, deduped, quarantined)
      -> Gold (aggregated, KPI-computed, risk-scored)
        -> Semantic (RDF-annotated, SKOS-coded, DCAT-cataloged)
          -> AI Context (compressed, LLM-optimized, validated)
```

## 5. Deployment Modes

### Local Development
```bash
python -m orchestration.pipeline_runner --mode full
```

### Databricks Deployment
Each layer deploys as a Databricks notebook with:
- Unity Catalog schemas per layer (bronze/silver/gold/semantic)
- Delta Lake tables with ACID transactions
- Databricks Workflows for scheduling

### Containerized
Docker image with Spark + Delta Lake for any Kubernetes cluster.
