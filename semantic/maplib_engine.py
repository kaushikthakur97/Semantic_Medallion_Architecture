"""
=============================================================================
SEMANTIC KNOWLEDGE SPACE — maplib RDF Engine
=============================================================================

Core engine for the Semantic Medallion Architecture. Uses maplib (Rust-backed,
Apache Arrow-native) for DataFrame→RDF mapping via OTTR templates.

maplib replaces: rdflib, SPARQLWrapper, OWL-RL, and all hand-rolled RDF.
Built-in: SPARQL engine, OTTR template expansion, Turtle/JSON-LD serialization,
native Parquet export (→ Unity Catalog Volumes / Delta tables).

Architecture:
  1. Gold Delta tables → Spark/Polars DataFrames
  2. DataFrames + OTTR templates → maplib RDF knowledge graph
  3. RDF graph → SPARQL queries, SHACL validation, Turtle/JSON-LD export
  4. Serialized graph → Unity Catalog Volume / Delta table

References:
  - maplib: https://pypi.org/project/maplib/
  - OTTR: https://www.w3.org/TR/ottr/
  - W3C Semantic Web: https://www.w3.org/standards/semanticweb/
=============================================================================
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import polars as pl

from maplib import (
    IRI,
    Literal,
    Model,
    Parameter,
    RDFType,
    SolutionMappings,
    Template,
    Triple,
    Variable,
    ValidationReport,
)

logger = logging.getLogger(__name__)


# =============================================================================
# NAMESPACE CONSTANTS
# =============================================================================

NAMESPACES: Dict[str, str] = {
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "dct": "http://purl.org/dc/terms/",
    "dcat": "http://www.w3.org/ns/dcat#",
    "prov": "http://www.w3.org/ns/prov#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "sh": "http://www.w3.org/ns/shacl#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "sm": "https://semanticmedallion.dev/",
    "glossary": "https://semanticmedallion.dev/glossary/",
    "metric": "https://semanticmedallion.dev/metrics/",
    "dataset": "https://semanticmedallion.dev/datasets/",
    "code": "https://semanticmedallion.dev/codes/",
    "relationship": "https://semanticmedallion.dev/relationships/",
    "template": "https://semanticmedallion.dev/templates/",
}

# Standard IRI shortcuts
SKOS_CONCEPT = IRI(NAMESPACES["skos"] + "Concept")
SKOS_CONCEPT_SCHEME = IRI(NAMESPACES["skos"] + "ConceptScheme")
SKOS_PREF_LABEL = IRI(NAMESPACES["skos"] + "prefLabel")
SKOS_DEFINITION = IRI(NAMESPACES["skos"] + "definition")
SKOS_NOTATION = IRI(NAMESPACES["skos"] + "notation")
SKOS_IN_SCHEME = IRI(NAMESPACES["skos"] + "inScheme")
SKOS_BROADER = IRI(NAMESPACES["skos"] + "broader")
SKOS_NARROWER = IRI(NAMESPACES["skos"] + "narrower")
RDF_TYPE = IRI(NAMESPACES["rdf"] + "type")
DCT_TITLE = IRI(NAMESPACES["dct"] + "title")
DCT_DESCRIPTION = IRI(NAMESPACES["dct"] + "description")
DCT_CREATED = IRI(NAMESPACES["dct"] + "created")
DCT_MODIFIED = IRI(NAMESPACES["dct"] + "modified")
DCAT_DATASET = IRI(NAMESPACES["dcat"] + "Dataset")
DCAT_DISTRIBUTION = IRI(NAMESPACES["dcat"] + "Distribution")


# =============================================================================
# NUMERIC IRIS for Literal typing
# =============================================================================

XSD_DECIMAL = IRI(NAMESPACES["xsd"] + "decimal")
XSD_INTEGER = IRI(NAMESPACES["xsd"] + "integer")
XSD_STRING = IRI(NAMESPACES["xsd"] + "string")
XSD_DATE = IRI(NAMESPACES["xsd"] + "date")


# =============================================================================
# OTTR TEMPLATE DEFINITIONS
# =============================================================================

@dataclass
class TemplateSpec:
    """Specification for an OTTR template — defines the signature and triple
    patterns that map DataFrame columns to RDF predicates."""
    iri: str
    parameters: List[Tuple[str, Any]]  # (name, RDFType)
    instances: List[Tuple[Variable, IRI, Any]]  # (subject, predicate, object)


# =============================================================================
# MAPLIB SEMANTIC ENGINE
# =============================================================================

class SemanticKnowledgeSpace:
    """
    Wraps maplib.Model for the Semantic Medallion Architecture.

    Provides:
      - OTTR template registration for DataFrame→RDF mapping
      - SPARQL query interface (returns Polars DataFrames)
      - Turtle, JSON-LD, NTriples serialization
      - Native Parquet export (for Unity Catalog Volumes)
      - SHACL validation via pyshacl fallback
      - Graph metrics (triple count, namespace report)
    """

    def __init__(self, name: str = "semantic_medallion"):
        self.name = name
        self._model = Model()
        self._model.add_prefixes(NAMESPACES)
        self._templates: Dict[str, Template] = {}
        self._triple_count: int = 0
        logger.info(f"SemanticKnowledgeSpace '{name}' initialized with %d prefixes",
                     len(NAMESPACES))

    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------

    @property
    def model(self) -> Model:
        """Direct access to the underlying maplib Model."""
        return self._model

    @property
    def size(self) -> int:
        """Number of triples in the knowledge graph."""
        return self._model.size()

    @property
    def templates(self) -> Dict[str, Template]:
        """Registered OTTR templates."""
        return self._templates

    # -------------------------------------------------------------------------
    # Template Registration
    # -------------------------------------------------------------------------

    def register_template(
        self,
        iri: str,
        parameters: List[Tuple[str, Any]],
        instances: List[Triple],
    ) -> Template:
        """
        Register an OTTR template for later DataFrame mapping.

        Args:
            iri: Template IRI (e.g., 'https://semanticmedallion.dev/templates/GlossaryEntry')
            parameters: List of (name, RDFType) pairs
            instances: List of Triple patterns defining the template body

        Returns:
            The registered Template object
        """
        params = []
        for name, rdf_type in parameters:
            var = Variable(name)
            if rdf_type is not None:
                params.append(Parameter(variable=var, rdf_type=rdf_type))
            else:
                params.append(Parameter(variable=var))

        template = Template(IRI(iri), params, instances)
        self._model.add_template(template)
        self._templates[iri] = template
        logger.info("Registered template: %s (%d parameters, %d triples)",
                     iri, len(parameters), len(instances))
        return template

    # -------------------------------------------------------------------------
    # DataFrame → RDF Mapping
    # -------------------------------------------------------------------------

    def map_dataframe(
        self,
        template_iri: str,
        dataframe: pl.DataFrame,
    ) -> int:
        """
        Map a Polars DataFrame through a registered OTTR template to generate
        RDF triples.

        Args:
            template_iri: IRI of the registered template to use
            dataframe: Polars DataFrame with columns matching template parameters

        Returns:
            Number of new triples generated
        """
        if template_iri not in self._templates:
            raise KeyError(f"Template not registered: {template_iri}. "
                           f"Available: {list(self._templates.keys())}")

        before = self._model.size()
        template = self._templates[template_iri]
        self._model.map(template, dataframe)
        after = self._model.size()
        new_triples = after - before
        self._triple_count += new_triples
        logger.info("Mapped %d rows → %d triples via template %s",
                     len(dataframe), new_triples, template_iri)
        return new_triples

    def map_many(
        self,
        mappings: List[Tuple[str, pl.DataFrame]],
    ) -> int:
        """
        Map multiple DataFrames through their respective templates.

        Args:
            mappings: List of (template_iri, dataframe) tuples

        Returns:
            Total number of new triples generated
        """
        total = 0
        for template_iri, df in mappings:
            total += self.map_dataframe(template_iri, df)
        return total

    # -------------------------------------------------------------------------
    # SPARQL Query Interface
    # -------------------------------------------------------------------------

    def query(self, sparql: str, **kwargs) -> pl.DataFrame:
        """
        Execute a SPARQL query against the knowledge graph.

        Args:
            sparql: SPARQL query string
            **kwargs: Passed through to Model.query()

        Returns:
            Polars DataFrame with query results
        """
        logger.debug("SPARQL query: %s", sparql[:200])
        return self._model.query(sparql, **kwargs)

    def query_one(self, sparql: str) -> Optional[Dict[str, Any]]:
        """Execute a SPARQL query and return the first result row as dict."""
        result = self._model.query(sparql)
        if result is None or len(result) == 0:
            return None
        return dict(zip(result.columns, result.row(0)))

    def query_list(self, sparql: str) -> List[Dict[str, Any]]:
        """Execute a SPARQL query and return all rows as list of dicts."""
        result = self._model.query(sparql)
        if result is None or len(result) == 0:
            return []
        return [dict(zip(result.columns, row)) for row in result.iter_rows()]

    def ask(self, sparql_ask: str) -> bool:
        """
        Execute a SPARQL ASK query and return boolean result.

        maplib doesn't support ASK directly, so we convert to a SELECT
        with LIMIT 1 and check if any results are returned.
        """
        try:
            # Convert ASK to SELECT — maplib doesn't support ASK directly
            select_query = sparql_ask.replace("ASK", "SELECT *", 1)
            select_query = select_query.replace("ASK ", "SELECT * ", 1)
            if "SELECT *" not in select_query and "SELECT" not in select_query:
                select_query = "SELECT * WHERE " + sparql_ask[sparql_ask.index("{"):]
            if "LIMIT" not in select_query:
                select_query += " LIMIT 1"

            result = self._model.query(select_query)
            if result is None:
                return False
            return len(result) > 0
        except Exception as e:
            logger.debug("ASK query failed: %s", e)
            return False

    # -------------------------------------------------------------------------
    # SPARQL INSERT / CONSTRUCT
    # -------------------------------------------------------------------------

    def insert(self, construct_query: str) -> None:
        """
        Insert triples via SPARQL CONSTRUCT query.

        Args:
            construct_query: SPARQL CONSTRUCT query string
        """
        before = self._model.size()
        self._model.insert(construct_query)
        after = self._model.size()
        logger.info("SPARQL CONSTRUCT added %d triples", after - before)

    # -------------------------------------------------------------------------
    # Serialization
    # -------------------------------------------------------------------------

    def to_turtle(self, path: Union[str, Path]) -> Path:
        """Serialize the knowledge graph to Turtle (.ttl) format."""
        path = Path(path)
        self._model.write(str(path), format="turtle")
        logger.info("Exported Turtle: %s (%d triples)", path, self._model.size())
        return path

    def to_jsonld(self, path: Union[str, Path]) -> Path:
        """Serialize the knowledge graph to JSON-LD format."""
        path = Path(path)
        self._model.write(str(path), format="json-ld")
        logger.info("Exported JSON-LD: %s (%d triples)", path, self._model.size())
        return path

    def to_ntriples(self, path: Union[str, Path]) -> Path:
        """Serialize the knowledge graph to NTriples format."""
        path = Path(path)
        self._model.write(str(path), format="ntriples")
        logger.info("Exported NTriples: %s (%d triples)", path, self._model.size())
        return path

    def to_parquet(self, path: Union[str, Path]) -> Path:
        """
        Export the RDF graph as native Apache Parquet (via maplib's
        write_native_parquet). Writes a directory of Parquet files
        partitioned by predicate — ideal for Unity Catalog Volumes
        and Delta table integration.

        Args:
            path: Output directory path

        Returns:
            Path to the written Parquet directory
        """
        path = Path(path)
        # maplib write_native_parquet writes to an existing directory
        path.mkdir(parents=True, exist_ok=True)
        self._model.write_native_parquet(str(path))
        logger.info("Exported Native Parquet: %s (%d triples)", path, self._model.size())
        return path

    def to_delta(
        self,
        spark,
        catalog: str,
        schema: str,
        table: str,
        mode: str = "overwrite",
    ) -> None:
        """
        Write the knowledge graph to a Unity Catalog Delta table via Spark.

        The graph triples are converted to a Polars DataFrame (subject,
        predicate, object) and written via Spark to a Delta table with
        auto-compact enabled.

        Args:
            spark: Active SparkSession
            catalog: Unity Catalog catalog name
            schema: Unity Catalog schema name
            table: Table name
            mode: Write mode ('overwrite' or 'append')
        """
        full_table = f"{catalog}.{schema}.{table}"

        # Extract triples via SPARQL into a DataFrame
        triples_df = self._model.query("""
            SELECT ?subject ?predicate ?object WHERE {
                ?subject ?predicate ?object
            }
        """)

        if triples_df is None or len(triples_df) == 0:
            logger.warning("No triples to write to %s", full_table)
            return

        # Convert Polars → Pandas → Spark DataFrame
        pandas_df = triples_df.to_pandas()
        spark_df = spark.createDataFrame(pandas_df)

        spark_df.write \
            .mode(mode) \
            .option("mergeSchema", "true") \
            .option("delta.autoOptimize.optimizeWrite", "true") \
            .option("delta.autoOptimize.autoCompact", "true") \
            .option("delta.enableChangeDataFeed", "true") \
            .saveAsTable(full_table)

        logger.info("Written %d triples → %s", len(triples_df), full_table)

    # -------------------------------------------------------------------------
    # Graph Operations
    # -------------------------------------------------------------------------

    def get_triple_count(self) -> int:
        """Return total triple count in the knowledge graph."""
        return self._model.size()

    def get_prefixes(self) -> Dict[str, str]:
        """Return registered namespace prefixes."""
        return dict(NAMESPACES)

    def get_template_list(self) -> List[Dict[str, Any]]:
        """Return list of registered templates with metadata."""
        result = []
        for iri, template in self._templates.items():
            result.append({
                "iri": iri,
                "parameters": [str(p) for p in template.parameters],
                "instance_count": len(template.instances),
            })
        return result

    # -------------------------------------------------------------------------
    # Inference (maplib built-in)
    # -------------------------------------------------------------------------

    def infer(self) -> Any:
        """
        Run built-in OWL/RDFS inference via maplib.
        Requires maplib's inference engine to be available.
        """
        logger.info("Running inference...")
        result = self._model.infer()
        logger.info("Inference complete: graph size now %d", self._model.size())
        return result

    # -------------------------------------------------------------------------
    # Lifecycle
    # -------------------------------------------------------------------------

    def clear(self) -> None:
        """Reset the knowledge graph (re-initialize Model)."""
        self._model = Model()
        self._model.add_prefixes(NAMESPACES)
        self._templates.clear()
        self._triple_count = 0
        logger.info("SemanticKnowledgeSpace cleared")

    def close(self) -> None:
        """Release resources."""
        self.clear()
        logger.info("SemanticKnowledgeSpace closed")


# =============================================================================
# TEMPLATE FACTORY — Pre-built OTTR templates for the Semantic Medallion
# =============================================================================

def create_glossary_template() -> Template:
    """
    OTTR template: GlossaryEntry
    Maps business glossary entries to SKOS Concepts.
    Each Gold table column gets a glossary entry.
    """
    iri_var = Variable("iri")
    label_var = Variable("pref_label")
    defn_var = Variable("definition")
    scheme_var = Variable("concept_scheme")

    return Template(
        IRI(NAMESPACES["template"] + "GlossaryEntry"),
        [
            Parameter(variable=iri_var, rdf_type=RDFType.IRI),
            Parameter(variable=label_var),
            Parameter(variable=defn_var),
            Parameter(variable=scheme_var, rdf_type=RDFType.IRI),
        ],
        [
            Triple(iri_var, RDF_TYPE, SKOS_CONCEPT),
            Triple(iri_var, SKOS_PREF_LABEL, label_var),
            Triple(iri_var, SKOS_DEFINITION, defn_var),
            Triple(iri_var, SKOS_IN_SCHEME, scheme_var),
        ],
    )


def create_metric_template() -> Template:
    """
    OTTR template: MetricDefinition
    Maps KPI/metric definitions to RDF with formula, unit, and dimensions.
    """
    iri_var = Variable("iri")
    label_var = Variable("pref_label")
    defn_var = Variable("definition")
    formula_var = Variable("formula_sql")
    unit_var = Variable("unit")

    return Template(
        IRI(NAMESPACES["template"] + "MetricDefinition"),
        [
            Parameter(variable=iri_var, rdf_type=RDFType.IRI),
            Parameter(variable=label_var),
            Parameter(variable=defn_var),
            Parameter(variable=formula_var),
            Parameter(variable=unit_var),
        ],
        [
            Triple(iri_var, RDF_TYPE, IRI(NAMESPACES["sm"] + "Metric")),
            Triple(iri_var, SKOS_PREF_LABEL, label_var),
            Triple(iri_var, SKOS_DEFINITION, defn_var),
            Triple(iri_var, IRI(NAMESPACES["sm"] + "formula"), formula_var),
            Triple(iri_var, IRI(NAMESPACES["sm"] + "unit"), unit_var),
        ],
    )


def create_dataset_template() -> Template:
    """
    OTTR template: DCATDataset
    Maps Gold table catalog entries to DCAT Datasets.
    """
    iri_var = Variable("iri")
    title_var = Variable("title")
    desc_var = Variable("description")
    table_var = Variable("table_name")

    return Template(
        IRI(NAMESPACES["template"] + "DCATDataset"),
        [
            Parameter(variable=iri_var, rdf_type=RDFType.IRI),
            Parameter(variable=title_var),
            Parameter(variable=desc_var),
            Parameter(variable=table_var),
        ],
        [
            Triple(iri_var, RDF_TYPE, DCAT_DATASET),
            Triple(iri_var, DCT_TITLE, title_var),
            Triple(iri_var, DCT_DESCRIPTION, desc_var),
            Triple(iri_var, IRI(NAMESPACES["sm"] + "tableName"), table_var),
        ],
    )


def create_code_concept_template() -> Template:
    """
    OTTR template: CodeConcept
    Maps SME-authored code values (flood zones, occupancy types, etc.)
    to SKOS Concepts within a ConceptScheme.
    """
    iri_var = Variable("iri")
    notation_var = Variable("notation")
    label_var = Variable("pref_label")
    defn_var = Variable("definition")
    scheme_var = Variable("concept_scheme")

    return Template(
        IRI(NAMESPACES["template"] + "CodeConcept"),
        [
            Parameter(variable=iri_var, rdf_type=RDFType.IRI),
            Parameter(variable=notation_var),
            Parameter(variable=label_var),
            Parameter(variable=defn_var),
            Parameter(variable=scheme_var, rdf_type=RDFType.IRI),
        ],
        [
            Triple(iri_var, RDF_TYPE, SKOS_CONCEPT),
            Triple(iri_var, SKOS_NOTATION, notation_var),
            Triple(iri_var, SKOS_PREF_LABEL, label_var),
            Triple(iri_var, SKOS_DEFINITION, defn_var),
            Triple(iri_var, SKOS_IN_SCHEME, scheme_var),
        ],
    )


def create_relationship_template() -> Template:
    """
    OTTR template: EntityRelationship
    Maps entity join paths and cardinalities to RDF relationships.
    """
    iri_var = Variable("iri")
    source_var = Variable("source_entity")
    target_var = Variable("target_entity")
    join_var = Variable("join_condition")
    cardinality_var = Variable("cardinality")

    return Template(
        IRI(NAMESPACES["template"] + "EntityRelationship"),
        [
            Parameter(variable=iri_var, rdf_type=RDFType.IRI),
            Parameter(variable=source_var, rdf_type=RDFType.IRI),
            Parameter(variable=target_var, rdf_type=RDFType.IRI),
            Parameter(variable=join_var),
            Parameter(variable=cardinality_var),
        ],
        [
            Triple(iri_var, RDF_TYPE, IRI(NAMESPACES["sm"] + "Relationship")),
            Triple(iri_var, IRI(NAMESPACES["sm"] + "sourceEntity"), source_var),
            Triple(iri_var, IRI(NAMESPACES["sm"] + "targetEntity"), target_var),
            Triple(iri_var, IRI(NAMESPACES["sm"] + "joinCondition"), join_var),
            Triple(iri_var, IRI(NAMESPACES["sm"] + "cardinality"), cardinality_var),
        ],
    )


# =============================================================================
# CONVENIENCE BUILDER
# =============================================================================

def create_semantic_knowledge_space(
    with_default_templates: bool = True,
) -> SemanticKnowledgeSpace:
    """
    Factory for a pre-configured SemanticKnowledgeSpace.

    Args:
        with_default_templates: Register the 5 standard OTTR templates

    Returns:
        Fully initialized SemanticKnowledgeSpace
    """
    sks = SemanticKnowledgeSpace("semantic_medallion")

    if with_default_templates:
        for template in [
            create_glossary_template(),
            create_metric_template(),
            create_dataset_template(),
            create_code_concept_template(),
            create_relationship_template(),
        ]:
            sks._model.add_template(template)
            sks._templates[str(template.iri)] = template

        logger.info("SemanticKnowledgeSpace ready with %d default templates",
                     len(sks._templates))

    return sks
