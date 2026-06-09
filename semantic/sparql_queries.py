"""
=============================================================================
SEMANTIC KNOWLEDGE SPACE — SPARQL Query Library
=============================================================================

Pre-built SPARQL queries for common semantic lookups in the Semantic Medallion.
All queries use the standard namespace prefixes from maplib_engine.NAMESPACES.

Categories:
  1. Glossary Lookups — find business definitions for columns/metrics
  2. Metric Queries — retrieve KPI formulas, units, dimensions
  3. Dataset Catalog — discover Gold tables and their descriptions
  4. Code Resolution — resolve coded values to business meanings
  5. Relationship Traversal — find join paths between entities
  6. Validation Queries — check graph completeness and integrity

Usage:
    from semantic.maplib_engine import SemanticKnowledgeSpace
    from semantic.sparql_queries import SPARQL_QUERIES

    sks = SemanticKnowledgeSpace()
    result = sks.query(SPARQL_QUERIES["find_glossary_by_label"].format(term="Loss"))
=============================================================================
"""

from __future__ import annotations

from typing import Dict

# =============================================================================
# PREFIX BLOCK (prepended to all queries)
# =============================================================================

PREFIXES = """
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX dct: <http://purl.org/dc/terms/>
PREFIX dcat: <http://www.w3.org/ns/dcat#>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX sm: <https://semanticmedallion.dev/>
PREFIX glossary: <https://semanticmedallion.dev/glossary/>
PREFIX metric: <https://semanticmedallion.dev/metrics/>
PREFIX dataset: <https://semanticmedallion.dev/datasets/>
PREFIX code: <https://semanticmedallion.dev/codes/>
PREFIX relationship: <https://semanticmedallion.dev/relationships/>
"""


# =============================================================================
# 1. GLOSSARY LOOKUPS
# =============================================================================

GLOSSARY_QUERIES: Dict[str, str] = {

    # All glossary entries (SKOS Concepts)
    "all_glossary": PREFIXES + """
        SELECT ?concept ?label ?definition ?scheme WHERE {
            ?concept a skos:Concept ;
                skos:prefLabel ?label ;
                skos:definition ?definition ;
                skos:inScheme ?scheme .
        }
        ORDER BY ?label
    """,

    # Find glossary entries by label (fuzzy match via REGEX)
    "find_glossary_by_label": PREFIXES + """
        SELECT ?concept ?label ?definition WHERE {{
            ?concept a skos:Concept ;
                skos:prefLabel ?label ;
                skos:definition ?definition .
            FILTER(CONTAINS(LCASE(?label), LCASE("{term}")))
        }}
        ORDER BY ?label
    """,

    # Get single glossary entry by IRI
    "get_glossary_by_iri": PREFIXES + """
        SELECT ?label ?definition ?scheme WHERE {{
            <{iri}> a skos:Concept ;
                skos:prefLabel ?label ;
                skos:definition ?definition ;
                skos:inScheme ?scheme .
        }}
    """,

    # All glossary entries in a scheme
    "glossary_by_scheme": PREFIXES + """
        SELECT ?concept ?label ?definition WHERE {{
            ?concept a skos:Concept ;
                skos:prefLabel ?label ;
                skos:definition ?definition ;
                skos:inScheme <{scheme_iri}> .
        }}
        ORDER BY ?label
    """,

    # Check if a label exists in the glossary
    "glossary_label_exists": PREFIXES + """
        SELECT * WHERE {{
            ?concept a skos:Concept ;
                skos:prefLabel "{label}" .
        }}
        LIMIT 1
    """,
}


# =============================================================================
# 2. METRIC / KPI QUERIES
# =============================================================================

METRIC_QUERIES: Dict[str, str] = {

    # All metric definitions
    "all_metrics": PREFIXES + """
        SELECT ?metric ?label ?definition ?formula ?unit WHERE {
            ?metric a sm:Metric ;
                skos:prefLabel ?label ;
                skos:definition ?definition ;
                sm:formula ?formula ;
                sm:unit ?unit .
        }
        ORDER BY ?label
    """,

    # Find metric by name
    "find_metric": PREFIXES + """
        SELECT ?metric ?label ?definition ?formula ?unit WHERE {{
            ?metric a sm:Metric ;
                skos:prefLabel ?label ;
                skos:definition ?definition ;
                sm:formula ?formula ;
                sm:unit ?unit .
            FILTER(CONTAINS(LCASE(?label), LCASE("{term}")))
        }}
    """,

    # Get metric formula SQL
    "get_metric_formula": PREFIXES + """
        SELECT ?formula ?label WHERE {{
            <{metric_iri}> a sm:Metric ;
                skos:prefLabel ?label ;
                sm:formula ?formula .
        }}
    """,

    # Get all metrics with their Gold table source
    "metrics_with_source": PREFIXES + """
        SELECT ?metric ?label ?formula ?source_table WHERE {
            ?metric a sm:Metric ;
                skos:prefLabel ?label ;
                sm:formula ?formula .
            OPTIONAL {{ ?metric sm:sourceTable ?source_table }}
        }
        ORDER BY ?label
    """,
}


# =============================================================================
# 3. DATASET CATALOG (DCAT)
# =============================================================================

DATASET_QUERIES: Dict[str, str] = {

    # All Gold datasets
    "all_datasets": PREFIXES + """
        SELECT ?dataset ?title ?description ?table_name WHERE {
            ?dataset a dcat:Dataset ;
                dct:title ?title ;
                dct:description ?description ;
                sm:tableName ?table_name .
        }
        ORDER BY ?title
    """,

    # Dataset by table name
    "dataset_by_table": PREFIXES + """
        SELECT ?dataset ?title ?description WHERE {{
            ?dataset a dcat:Dataset ;
                dct:title ?title ;
                dct:description ?description ;
                sm:tableName "{table_name}" .
        }}
    """,

    # Dataset by IRI
    "dataset_by_iri": PREFIXES + """
        SELECT ?title ?description ?table_name WHERE {{
            <{iri}> a dcat:Dataset ;
                dct:title ?title ;
                dct:description ?description ;
                sm:tableName ?table_name .
        }}
    """,

    # Count datasets per schema
    "dataset_count": PREFIXES + """
        SELECT (COUNT(?dataset) AS ?count) WHERE {
            ?dataset a dcat:Dataset .
        }
    """,
}


# =============================================================================
# 4. CODE RESOLUTION
# =============================================================================

CODE_QUERIES: Dict[str, str] = {

    # All code concepts
    "all_codes": PREFIXES + """
        SELECT ?concept ?notation ?label ?definition ?scheme WHERE {
            ?concept a skos:Concept ;
                skos:notation ?notation ;
                skos:prefLabel ?label ;
                skos:definition ?definition ;
                skos:inScheme ?scheme .
        }
        ORDER BY ?scheme ?notation
    """,

    # Resolve a code value to its business meaning
    "resolve_code": PREFIXES + """
        SELECT ?label ?definition WHERE {{
            ?concept a skos:Concept ;
                skos:notation "{code_value}" ;
                skos:prefLabel ?label ;
                skos:definition ?definition ;
                skos:inScheme <{scheme_iri}> .
        }}
    """,

    # All codes in a scheme
    "codes_by_scheme": PREFIXES + """
        SELECT ?concept ?notation ?label ?definition WHERE {{
            ?concept a skos:Concept ;
                skos:notation ?notation ;
                skos:prefLabel ?label ;
                skos:definition ?definition ;
                skos:inScheme <{scheme_iri}> .
        }}
        ORDER BY ?notation
    """,

    # All code schemes
    "all_code_schemes": PREFIXES + """
        SELECT ?scheme ?label WHERE {
            ?scheme a skos:ConceptScheme ;
                skos:prefLabel ?label .
        }
        ORDER BY ?label
    """,

    # Find concepts by label fragment
    "find_code": PREFIXES + """
        SELECT ?concept ?notation ?label ?definition ?scheme WHERE {{
            ?concept a skos:Concept ;
                skos:notation ?notation ;
                skos:prefLabel ?label ;
                skos:definition ?definition ;
                skos:inScheme ?scheme .
            FILTER(CONTAINS(LCASE(?label), LCASE("{term}")))
        }}
        ORDER BY ?label
    """,

    # Check if a code value exists
    "code_exists": PREFIXES + """
        ASK {{
            ?concept a skos:Concept ;
                skos:notation "{code_value}" ;
                skos:inScheme <{scheme_iri}> .
        }}
    """,
}


# =============================================================================
# 5. RELATIONSHIP / JOIN PATH QUERIES
# =============================================================================

RELATIONSHIP_QUERIES: Dict[str, str] = {

    # All entity relationships
    "all_relationships": PREFIXES + """
        SELECT ?rel ?source ?target ?join_condition ?cardinality WHERE {
            ?rel a sm:Relationship ;
                sm:sourceEntity ?source ;
                sm:targetEntity ?target ;
                sm:joinCondition ?join_condition ;
                sm:cardinality ?cardinality .
        }
    """,

    # Find join paths between two tables
    "find_join_path": PREFIXES + """
        SELECT ?rel ?source ?target ?join_condition ?cardinality WHERE {{
            ?rel a sm:Relationship ;
                sm:sourceEntity ?source ;
                sm:targetEntity ?target ;
                sm:joinCondition ?join_condition ;
                sm:cardinality ?cardinality .
            FILTER(
                (CONTAINS(LCASE(STR(?source)), LCASE("{table_a}")) &&
                 CONTAINS(LCASE(STR(?target)), LCASE("{table_b}"))) ||
                (CONTAINS(LCASE(STR(?source)), LCASE("{table_b}")) &&
                 CONTAINS(LCASE(STR(?target)), LCASE("{table_a}")))
            )
        }}
    """,

    # Relationships from a specific source
    "relationships_from": PREFIXES + """
        SELECT ?rel ?target ?join_condition ?cardinality WHERE {{
            ?rel a sm:Relationship ;
                sm:sourceEntity <{entity_iri}> ;
                sm:targetEntity ?target ;
                sm:joinCondition ?join_condition ;
                sm:cardinality ?cardinality .
        }}
    """,
}


# =============================================================================
# 6. GRAPH INTEGRITY & VALIDATION
# =============================================================================

INTEGRITY_QUERIES: Dict[str, str] = {

    # Count total triples
    "triple_count": PREFIXES + """
        SELECT (COUNT(*) AS ?total) WHERE {
            ?s ?p ?o .
        }
    """,

    # Distinct predicate types
    "predicate_types": PREFIXES + """
        SELECT ?predicate (COUNT(*) AS ?usage_count) WHERE {
            ?s ?predicate ?o .
        }
        GROUP BY ?predicate
        ORDER BY DESC(?usage_count)
    """,

    # Concepts missing prefLabels
    "concepts_without_labels": PREFIXES + """
        SELECT ?concept WHERE {
            ?concept a skos:Concept .
            FILTER NOT EXISTS { ?concept skos:prefLabel ?label }
        }
    """,

    # Metrics missing formulas
    "metrics_without_formulas": PREFIXES + """
        SELECT ?metric WHERE {
            ?metric a sm:Metric .
            FILTER NOT EXISTS { ?metric sm:formula ?formula }
        }
    """,

    # Datasets missing table names
    "datasets_without_tables": PREFIXES + """
        SELECT ?dataset WHERE {
            ?dataset a dcat:Dataset .
            FILTER NOT EXISTS { ?dataset sm:tableName ?table }
        }
    """,

    # Orphan concepts (no scheme)
    "orphan_concepts": PREFIXES + """
        SELECT ?concept WHERE {
            ?concept a skos:Concept .
            FILTER NOT EXISTS { ?concept skos:inScheme ?scheme }
        }
    """,

    # Count by RDF type
    "count_by_type": PREFIXES + """
        SELECT ?type (COUNT(?entity) AS ?count) WHERE {
            ?entity a ?type .
        }
        ORDER BY DESC(?count)
    """,

    # Full graph statistics
    "graph_stats": PREFIXES + """
        SELECT
            (COUNT(DISTINCT ?s) AS ?subjects)
            (COUNT(DISTINCT ?p) AS ?predicates)
            (COUNT(DISTINCT ?o) AS ?objects)
            (COUNT(*) AS ?triples)
        WHERE {
            ?s ?p ?o .
        }
    """,
}


# =============================================================================
# 7. AI CONTEXT QUERIES
# =============================================================================

AI_CONTEXT_QUERIES: Dict[str, str] = {

    # Compact semantic context for LLM injection
    "compact_context": PREFIXES + """
        SELECT ?label ?definition ?formula ?unit WHERE {
            { ?entity a skos:Concept ; skos:prefLabel ?label ; skos:definition ?definition }
            UNION
            { ?entity a sm:Metric ; skos:prefLabel ?label ; skos:definition ?definition ; sm:formula ?formula ; sm:unit ?unit }
        }
    """,

    # Get all glossary terms for NL→SQL mapping
    "nl_to_sql_context": PREFIXES + """
        SELECT ?term ?definition ?table_name ?formula WHERE {
            {
                ?concept a skos:Concept ;
                    skos:prefLabel ?term ;
                    skos:definition ?definition .
            }
            OPTIONAL {
                ?metric a sm:Metric ;
                    skos:prefLabel ?term ;
                    sm:formula ?formula ;
                    sm:sourceTable ?table_name .
            }
        }
    """,

    # Get dataset metadata for schema-aware AI queries
    "schema_context": PREFIXES + """
        SELECT ?table_name ?title ?description WHERE {
            ?dataset a dcat:Dataset ;
                dct:title ?title ;
                dct:description ?description ;
                sm:tableName ?table_name .
        }
    """,
}


# =============================================================================
# QUERY BUILDER — Dynamic SPARQL Construction
# =============================================================================

def build_glossary_search(
    term: str,
    limit: int = 20,
) -> str:
    """Build a SPARQL query to search glossary by term across label and definition."""
    return PREFIXES + f"""
        SELECT ?concept ?label ?definition ?scheme WHERE {{
            ?concept a skos:Concept ;
                skos:prefLabel ?label ;
                skos:definition ?definition ;
                skos:inScheme ?scheme .
            FILTER(
                CONTAINS(LCASE(?label), LCASE("{term}")) ||
                CONTAINS(LCASE(?definition), LCASE("{term}"))
            )
        }}
        ORDER BY ?label
        LIMIT {limit}
    """


def build_resolve_field(
    field_name: str,
    code_value: str,
) -> str:
    """Build a SPARQL query to resolve a coded field value to its business meaning."""
    return PREFIXES + f"""
        SELECT ?label ?definition WHERE {{
            ?concept a skos:Concept ;
                skos:notation "{code_value}" ;
                skos:prefLabel ?label ;
                skos:definition ?definition ;
                skos:inScheme <{NAMESPACES['code']}{field_name}> .
        }}
    """


def build_join_path(
    table_a: str,
    table_b: str,
) -> str:
    """Build a SPARQL query to find join paths between two Gold tables."""
    return PREFIXES + f"""
        SELECT ?source ?target ?join_condition ?cardinality WHERE {{
            ?rel a sm:Relationship ;
                sm:sourceEntity ?source ;
                sm:targetEntity ?target ;
                sm:joinCondition ?join_condition ;
                sm:cardinality ?cardinality .
            FILTER(
                (CONTAINS(LCASE(STR(?source)), LCASE("{table_a}")) &&
                 CONTAINS(LCASE(STR(?target)), LCASE("{table_b}"))) ||
                (CONTAINS(LCASE(STR(?source)), LCASE("{table_b}")) &&
                 CONTAINS(LCASE(STR(?target)), LCASE("{table_a}")))
            )
        }}
    """


# =============================================================================
# MERGED QUERY CATALOG
# =============================================================================

NAMESPACES: Dict[str, str] = {
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "dct": "http://purl.org/dc/terms/",
    "dcat": "http://www.w3.org/ns/dcat#",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "sm": "https://semanticmedallion.dev/",
    "glossary": "https://semanticmedallion.dev/glossary/",
    "metric": "https://semanticmedallion.dev/metrics/",
    "dataset": "https://semanticmedallion.dev/datasets/",
    "code": "https://semanticmedallion.dev/codes/",
    "relationship": "https://semanticmedallion.dev/relationships/",
}

SPARQL_QUERIES: Dict[str, str] = {
    **GLOSSARY_QUERIES,
    **METRIC_QUERIES,
    **DATASET_QUERIES,
    **CODE_QUERIES,
    **RELATIONSHIP_QUERIES,
    **INTEGRITY_QUERIES,
    **AI_CONTEXT_QUERIES,
}
