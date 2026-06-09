"""
=============================================================================
SEMANTIC KNOWLEDGE SPACE — SHACL Validation Shapes
=============================================================================

SHACL (Shapes Constraint Language) shapes for validating the RDF knowledge
graph quality. Uses pyshacl since maplib's SHACL is enterprise-only.

Validation Rules:
  1. Every SKOS Concept must have prefLabel + definition
  2. Every Metric must have a formula
  3. Every Dataset must have a tableName
  4. Every Code concept must have notation + inScheme
  5. Join relationships must have valid source/target entities

Usage:
    from semantic.shacl_shapes import validate_graph
    conforms, report = validate_graph(turtle_file, shapes_file)
=============================================================================
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Tuple

logger = logging.getLogger(__name__)

# =============================================================================
# SHACL SHAPES — Turtle Format
# =============================================================================

SHACL_SHAPES_TTL = """
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix dcat: <http://www.w3.org/ns/dcat#> .
@prefix sm: <https://semanticmedallion.dev/> .

# ---------------------------------------------------------------------------
# 1. SKOS Concept Shape — Every concept must be complete
# ---------------------------------------------------------------------------

sm:SKOSConceptShape a sh:NodeShape ;
    sh:targetClass skos:Concept ;
    sh:property [
        sh:path skos:prefLabel ;
        sh:minCount 1 ;
        sh:datatype xsd:string ;
        sh:message "Every SKOS Concept must have a preferred label (skos:prefLabel)"@en
    ] ;
    sh:property [
        sh:path skos:definition ;
        sh:minCount 1 ;
        sh:datatype xsd:string ;
        sh:message "Every SKOS Concept must have a definition (skos:definition)"@en
    ] ;
    sh:property [
        sh:path skos:inScheme ;
        sh:minCount 1 ;
        sh:nodeKind sh:IRI ;
        sh:message "Every SKOS Concept must belong to a ConceptScheme (skos:inScheme)"@en
    ] .

# ---------------------------------------------------------------------------
# 2. Metric Definition Shape — Every KPI must be computable
# ---------------------------------------------------------------------------

sm:MetricDefinitionShape a sh:NodeShape ;
    sh:targetClass sm:Metric ;
    sh:property [
        sh:path skos:prefLabel ;
        sh:minCount 1 ;
        sh:message "Every Metric must have a label"@en
    ] ;
    sh:property [
        sh:path skos:definition ;
        sh:minCount 1 ;
        sh:message "Every Metric must have a definition explaining what it measures"@en
    ] ;
    sh:property [
        sh:path sm:formula ;
        sh:minCount 1 ;
        sh:message "Every Metric must have a formula (SQL expression or calculation)"@en
    ] ;
    sh:property [
        sh:path sm:unit ;
        sh:minCount 1 ;
        sh:message "Every Metric must specify its unit of measurement"@en
    ] .

# ---------------------------------------------------------------------------
# 3. DCAT Dataset Shape — Every Gold table must be cataloged
# ---------------------------------------------------------------------------

sm:DCATDatasetShape a sh:NodeShape ;
    sh:targetClass dcat:Dataset ;
    sh:property [
        sh:path dct:title ;
        sh:minCount 1 ;
        sh:message "Every Dataset must have a title"@en
    ] ;
    sh:property [
        sh:path dct:description ;
        sh:minCount 1 ;
        sh:message "Every Dataset must have a description"@en
    ] ;
    sh:property [
        sh:path sm:tableName ;
        sh:minCount 1 ;
        sh:message "Every Dataset must reference a Delta table via sm:tableName"@en
    ] .

# ---------------------------------------------------------------------------
# 4. Code Concept Shape — Every code value must be traceable
# ---------------------------------------------------------------------------

sm:CodeConceptShape a sh:NodeShape ;
    sh:targetClass skos:Concept ;
    sh:property [
        sh:path skos:notation ;
        sh:minCount 1 ;
        sh:message "Every Code Concept must have a notation (the coded value)"@en
    ] .

# ---------------------------------------------------------------------------
# 5. Relationship Shape — Every join path must be valid
# ---------------------------------------------------------------------------

sm:RelationshipShape a sh:NodeShape ;
    sh:targetClass sm:Relationship ;
    sh:property [
        sh:path sm:sourceEntity ;
        sh:minCount 1 ;
        sh:nodeKind sh:IRI ;
        sh:message "Every Relationship must have a source entity"@en
    ] ;
    sh:property [
        sh:path sm:targetEntity ;
        sh:minCount 1 ;
        sh:nodeKind sh:IRI ;
        sh:message "Every Relationship must have a target entity"@en
    ] ;
    sh:property [
        sh:path sm:joinCondition ;
        sh:minCount 1 ;
        sh:message "Every Relationship must specify a join condition"@en
    ] ;
    sh:property [
        sh:path sm:cardinality ;
        sh:minCount 1 ;
        sh:message "Every Relationship must specify cardinality (1:1, 1:N, N:M)"@en
    ] .

# ---------------------------------------------------------------------------
# 6. Gold Column Glossary Coverage — Every Gold column must have a glossary entry
# ---------------------------------------------------------------------------

sm:GlossaryCoverageShape a sh:NodeShape ;
    sh:targetClass dcat:Dataset ;
    sh:property [
        sh:path sm:hasGlossaryEntry ;
        sh:minCount 1 ;
        sh:message "Every Gold table must have at least one glossary entry for its columns"@en
    ] .

# ---------------------------------------------------------------------------
# 7. ConceptScheme Shape
# ---------------------------------------------------------------------------

sm:ConceptSchemeShape a sh:NodeShape ;
    sh:targetClass skos:ConceptScheme ;
    sh:property [
        sh:path skos:prefLabel ;
        sh:minCount 1 ;
        sh:message "Every ConceptScheme must have a label"@en
    ] .
"""

# =============================================================================
# VALIDATION FUNCTIONS
# =============================================================================

def create_shapes_file(path: str | Path = "shacl_shapes.ttl") -> Path:
    """Write the SHACL shapes to a Turtle file for use with pyshacl."""
    path = Path(path)
    path.write_text(SHACL_SHAPES_TTL, encoding="utf-8")
    logger.info("SHACL shapes written to %s", path)
    return path


def validate_graph(
    data_graph_path: str | Path,
    shapes_path: str | Path | None = None,
) -> Tuple[bool, str, str]:
    """
    Validate an RDF graph against the Semantic Medallion SHACL shapes.

    Uses pyshacl for validation since maplib's built-in SHACL requires
    an enterprise license.

    Args:
        data_graph_path: Path to the Turtle/JSON-LD file to validate
        shapes_path: Path to SHACL shapes Turtle file (auto-created if None)

    Returns:
        Tuple of (conforms: bool, report_text: str, report_graph: str)
    """
    try:
        from pyshacl import validate as shacl_validate
    except ImportError:
        logger.error("pyshacl not installed. Run: pip install pyshacl")
        return False, "pyshacl not installed", ""

    if shapes_path is None:
        shapes_path = create_shapes_file()
    else:
        shapes_path = Path(shapes_path)

    data_graph_path = Path(data_graph_path)

    if not data_graph_path.exists():
        return False, f"Data graph file not found: {data_graph_path}", ""

    if not shapes_path.exists():
        return False, f"SHACL shapes file not found: {shapes_path}", ""

    logger.info("Validating %s against SHACL shapes...", data_graph_path)

    conforms, report_graph, report_text = shacl_validate(
        str(data_graph_path),
        shacl_graph=str(shapes_path),
        inference='rdfs',
    )

    if conforms:
        logger.info("SHACL validation PASSED")
    else:
        logger.warning("SHACL validation FAILED:\n%s", report_text[:1000])

    return conforms, report_text, report_graph


def validate_from_sks(
    sks,  # SemanticKnowledgeSpace
) -> Tuple[bool, str]:
    """
    Validate a SemanticKnowledgeSpace instance via pyshacl.

    Exports the SKS to a temporary Turtle file, then runs SHACL validation.

    Args:
        sks: SemanticKnowledgeSpace instance with populated RDF graph

    Returns:
        Tuple of (conforms: bool, report_text: str)
    """
    import tempfile
    from pathlib import Path

    with tempfile.NamedTemporaryFile(suffix=".ttl", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        sks.to_turtle(tmp_path)
        conforms, report_text, _ = validate_graph(tmp_path)
        return conforms, report_text
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


# =============================================================================
# FAST INTEGRITY CHECKS (SPARQL-based, no SHACL engine needed)
# =============================================================================

def check_glossary_completeness(sks) -> dict:
    """SPARQL-based check: all concepts have labels, definitions, and schemes."""
    from semantic.sparql_queries import INTEGRITY_QUERIES

    results = {}

    orphans = sks.query(INTEGRITY_QUERIES["orphan_concepts"])
    results["orphan_concepts"] = len(orphans) if orphans is not None else 0

    no_label = sks.query(INTEGRITY_QUERIES["concepts_without_labels"])
    results["concepts_without_labels"] = len(no_label) if no_label is not None else 0

    no_formula = sks.query(INTEGRITY_QUERIES["metrics_without_formulas"])
    results["metrics_without_formulas"] = len(no_formula) if no_formula is not None else 0

    no_table = sks.query(INTEGRITY_QUERIES["datasets_without_tables"])
    results["datasets_without_tables"] = len(no_table) if no_table is not None else 0

    stats = sks.query(INTEGRITY_QUERIES["graph_stats"])
    if stats is not None and len(stats) > 0:
        results["total_triples"] = stats.row(0)[3]
        results["unique_subjects"] = stats.row(0)[0]
        results["unique_predicates"] = stats.row(0)[1]

    results["is_valid"] = (
        results["orphan_concepts"] == 0
        and results["concepts_without_labels"] == 0
        and results["metrics_without_formulas"] == 0
    )

    return results
