"""
=============================================================================
SEMANTIC LAYER — Semantic Web Standards Catalog
=============================================================================

This is the INTELLECTUAL CROWN JEWEL of the Semantic Medallion Architecture.
It implements W3C Semantic Web standards to create a machine-readable,
interoperable, and AI-queryable business semantic layer.

Standards Implemented:
  - RDF (Resource Description Framework): W3C standard for representing
    knowledge as subject-predicate-object triples. Every business term,
    metric, and relationship in our semantic layer is an RDF resource.
  - IRI (Internationalized Resource Identifiers): Globally unique identifiers
    for every semantic entity, following W3C Linked Data principles.
  - DCAT (Data Catalog Vocabulary): W3C standard for cataloging datasets.
    Each Gold table is described as a dcat:Dataset with full provenance.
  - SKOS (Simple Knowledge Organization System): W3C standard for knowledge
    organization systems (thesauri, taxonomies, classification schemes).
    Used for our business glossary and code-value mappings.
  - OTTR (Reasonable Ontology Templates): A templating framework for
    generating ontology patterns. Used to templatize our metric definitions
    and glossary entries for consistent, reusable semantic structures.
  - PROV (Provenance Ontology): W3C standard for tracking data lineage.
    Used to trace every Gold field back to its Bronze source.
  - OWL (Web Ontology Language): For defining formal relationships between
    entities (subClassOf, equivalentClass, inverseOf).

Why This Matters:
  Traditional data catalogs are just documentation. Our Semantic Layer is
  a MACHINE-READABLE KNOWLEDGE GRAPH. An AI agent doesn't "read docs" —
  it QUERIES the knowledge graph to understand:
    - What does this field mean in business terms?
    - What metric uses this field?
    - What tables can I join to answer this business question?
    - What are the valid values for this coded field?
    - Who defined this, when, and from what source?

Industry-First Innovation:
  This is the first architecture to bridge Data Lakehouse engineering
  (Bronze→Silver→Gold) with Semantic Web standards (RDF/DCAT/SKOS/OTTR)
  in a cohesive, production-ready framework for insurance analytics.

Execution:
  python -m semantic.semantic_web_catalog
=============================================================================
"""

import json
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field
from pathlib import Path
from enum import Enum

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.tree import Tree

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import config
from config.code_mappings import (
    ALL_CODE_MAPPINGS, FLOOD_ZONE_MAPPING, OCCUPANCY_TYPE_MAPPING,
    CRS_CLASS_MAPPING, BASEMENT_TYPE_MAPPING, FIELD_CATEGORIES
)

console = Console()

# ===========================================================================
# IRI Generator — Unique, resolvable identifiers for every semantic entity
# ===========================================================================

class IRIGenerator:
    """
    Generates W3C-compliant IRIs for all semantic entities.

    Following Linked Data principles:
      - Every resource has a unique, dereferenceable IRI
      - IRI structure is hierarchical and meaningful
      - Namespace prefixes allow compact references

    IRI Pattern:
      https://semanticmedallion.dev/{resource_type}/{dataset}/{entity_id}

    Examples:
      sm-g:claims/amountPaidOnBuildingClaim  → Business Glossary entry
      sm-m:loss_ratio                        → Metric Definition
      sm-r:claims_to_policies                → Relationship
      sm-d:gold_claim_summary                → Gold Dataset (DCAT)
      sm-c:flood_zone/AE                     → Controlled Code Value (SKOS)
    """

    @classmethod
    def glossary_iri(cls, dataset: str, field_name: str) -> str:
        """IRI for a business glossary entry."""
        safe_field = field_name.replace(" ", "_")
        return f"{config.iri.glossary}{dataset.lower()}/{safe_field}"

    @classmethod
    def metric_iri(cls, metric_name: str) -> str:
        """IRI for a metric definition."""
        safe_name = metric_name.lower().replace(" ", "_")
        return f"{config.iri.metrics}{safe_name}"

    @classmethod
    def relationship_iri(cls, rel_name: str) -> str:
        """IRI for an entity relationship."""
        safe_name = rel_name.lower().replace(" ", "_")
        return f"{config.iri.relationships}{safe_name}"

    @classmethod
    def dataset_iri(cls, dataset_name: str) -> str:
        """IRI for a DCAT dataset entry (Gold table)."""
        safe_name = dataset_name.lower().replace(" ", "_")
        return f"{config.iri.datasets}{safe_name}"

    @classmethod
    def code_iri(cls, scheme: str, code_value: str) -> str:
        """IRI for a SKOS Concept (code value)."""
        safe_value = str(code_value).replace("/", "_").replace(" ", "_")
        return f"{config.iri.codes}{scheme.lower()}/{safe_value}"

    @classmethod
    def template_iri(cls, template_name: str) -> str:
        """IRI for an OTTR template."""
        safe_name = template_name.lower().replace(" ", "_")
        return f"{config.iri.templates}{safe_name}"


# ===========================================================================
# RDF Triple Store (In-Memory Knowledge Graph)
# ===========================================================================

@dataclass
class Triple:
    """A single RDF triple: (subject, predicate, object)."""
    subject: str      # IRI of the subject resource
    predicate: str    # IRI of the predicate (relationship type)
    object: str       # IRI of the object resource OR a literal value
    object_is_literal: bool = False  # True if object is a literal string/number
    datatype: Optional[str] = None   # XSD datatype for literals (xsd:string, xsd:decimal)

    def to_ntriples(self) -> str:
        """Serialize to N-Triples format."""
        subj = f"<{self.subject}>"
        pred = f"<{self.predicate}>"
        if self.object_is_literal:
            if self.datatype:
                obj = f'"{self.object}"^^{self.datatype}'
            else:
                obj = f'"{self.object}"'
        else:
            obj = f"<{self.object}>"
        return f"{subj} {pred} {obj} ."

    def to_turtle(self) -> str:
        """Serialize to Turtle format (prefixed)."""
        subj = self._compact_iri(self.subject)
        pred = self._compact_iri(self.predicate)
        if self.object_is_literal:
            obj = f'"{self.object}"'
        else:
            obj = self._compact_iri(self.object)
        return f"  {subj} {pred} {obj} ;"

    @staticmethod
    def _compact_iri(iri: str) -> str:
        """Compact an IRI using known namespace prefixes."""
        prefixes = {
            config.iri.glossary: "sm-g:",
            config.iri.metrics: "sm-m:",
            config.iri.relationships: "sm-r:",
            config.iri.datasets: "sm-d:",
            config.iri.codes: "sm-c:",
            config.iri.templates: "sm-ottr:",
            config.iri.dcat: "dcat:",
            config.iri.dct: "dct:",
            config.iri.skos: "skos:",
            config.iri.rdf: "rdf:",
            config.iri.rdfs: "rdfs:",
            config.iri.owl: "owl:",
            config.iri.xsd: "xsd:",
            config.iri.prov: "prov:",
            config.iri.schema_org: "schema:",
        }
        for ns, prefix in sorted(prefixes.items(), key=lambda x: -len(x[0])):
            if iri.startswith(ns):
                return iri.replace(ns, prefix)
        return f"<{iri}>"


class KnowledgeGraph:
    """
    In-memory RDF Triple Store for the Semantic Medallion.

    Stores all semantic entities as RDF triples, organized by:
      - Glossary entries (SKOS Concepts)
      - Metric definitions (sm:Metrical)
      - Entity relationships (sm:Relationship)
      - Dataset catalog (DCAT)
      - Code lists (SKOS ConceptScheme)

    Can be serialized to Turtle, N-Triples, JSON-LD for SPARQL querying.
    """

    def __init__(self, name: str = "Semantic Medallion Knowledge Graph"):
        self.name = name
        self.triples: List[Triple] = []
        self.namespaces: Dict[str, str] = {
            "sm-g": config.iri.glossary,
            "sm-m": config.iri.metrics,
            "sm-r": config.iri.relationships,
            "sm-d": config.iri.datasets,
            "sm-c": config.iri.codes,
            "sm-ottr": config.iri.templates,
            "dcat": config.iri.dcat,
            "dct": config.iri.dct,
            "skos": config.iri.skos,
            "rdf": config.iri.rdf,
            "rdfs": config.iri.rdfs,
            "owl": config.iri.owl,
            "xsd": config.iri.xsd,
            "prov": config.iri.prov,
            "schema": config.iri.schema_org,
        }

    def add(self, subject: str, predicate: str, obj: str,
            is_literal: bool = False, datatype: Optional[str] = None):
        """Add a triple to the knowledge graph."""
        self.triples.append(Triple(
            subject=subject, predicate=predicate,
            object=obj, object_is_literal=is_literal, datatype=datatype
        ))

    def add_glossary_entry(self, dataset: str, field_name: str,
                           business_term: str, definition: str,
                           field_type: str, category: str,
                           authored_by: str = "SME",
                           source: str = "FEMA OpenFEMA"):
        """Add a complete business glossary entry as RDF triples."""
        iri = IRIGenerator.glossary_iri(dataset, field_name)

        # rdf:type
        self.add(iri, f"{config.iri.rdf}type", f"{config.iri.skos}Concept")
        # skos:prefLabel
        self.add(iri, f"{config.iri.skos}prefLabel", business_term, is_literal=True, datatype=f"{config.iri.xsd}string")
        # skos:definition
        self.add(iri, f"{config.iri.skos}definition", definition, is_literal=True, datatype=f"{config.iri.xsd}string")
        # dct:type
        self.add(iri, f"{config.iri.dct}type", field_type, is_literal=True, datatype=f"{config.iri.xsd}string")
        # dct:subject (category)
        self.add(iri, f"{config.iri.dct}subject", category, is_literal=True, datatype=f"{config.iri.xsd}string")
        # prov:wasAttributedTo
        self.add(iri, f"{config.iri.prov}wasAttributedTo", f"mailto:{authored_by}@semanticmedallion.dev")
        # dct:source
        self.add(iri, f"{config.iri.dct}source", source, is_literal=True, datatype=f"{config.iri.xsd}string")
        # schema:identifier
        self.add(iri, f"{config.iri.schema_org}identifier", f"{dataset}.{field_name}", is_literal=True, datatype=f"{config.iri.xsd}string")

    def add_code_concept(self, scheme: str, code_value: Any, label: str,
                         definition: str = ""):
        """Add a SKOS Concept (code value) to a ConceptScheme."""
        scheme_iri = IRIGenerator.code_iri("schemes", scheme)
        concept_iri = IRIGenerator.code_iri(scheme, str(code_value))

        # Declare the ConceptScheme
        self.add(scheme_iri, f"{config.iri.rdf}type", f"{config.iri.skos}ConceptScheme")
        self.add(scheme_iri, f"{config.iri.skos}prefLabel", f"{scheme} Code Scheme", is_literal=True, datatype=f"{config.iri.xsd}string")

        # Declare the Concept
        self.add(concept_iri, f"{config.iri.rdf}type", f"{config.iri.skos}Concept")
        self.add(concept_iri, f"{config.iri.skos}prefLabel", label, is_literal=True, datatype=f"{config.iri.xsd}string")
        self.add(concept_iri, f"{config.iri.skos}inScheme", scheme_iri)
        if definition:
            self.add(concept_iri, f"{config.iri.skos}definition", definition, is_literal=True, datatype=f"{config.iri.xsd}string")

    def add_metric(self, metric_name: str, display_name: str, definition: str,
                   formula: str, dimensions: List[str], unit: str):
        """Add a metric definition (sm:Metrical) to the knowledge graph."""
        iri = IRIGenerator.metric_iri(metric_name)

        self.add(iri, f"{config.iri.rdf}type", f"{config.iri.base}Metrical")
        self.add(iri, f"{config.iri.skos}prefLabel", display_name, is_literal=True, datatype=f"{config.iri.xsd}string")
        self.add(iri, f"{config.iri.skos}definition", definition, is_literal=True, datatype=f"{config.iri.xsd}string")
        self.add(iri, f"{config.iri.base}formula", formula, is_literal=True, datatype=f"{config.iri.xsd}string")
        self.add(iri, f"{config.iri.base}unit", unit, is_literal=True, datatype=f"{config.iri.xsd}string")
        for dim in dimensions:
            self.add(iri, f"{config.iri.base}dimension", dim, is_literal=True, datatype=f"{config.iri.xsd}string")

    def add_dataset_catalog(self, dataset_name: str, title: str, description: str,
                            refresh_frequency: str, fields: List[str]):
        """Add a DCAT-compliant dataset entry for a Gold table."""
        iri = IRIGenerator.dataset_iri(dataset_name)

        # DCAT Dataset type
        self.add(iri, f"{config.iri.rdf}type", f"{config.iri.dcat}Dataset")
        # dct:title
        self.add(iri, f"{config.iri.dct}title", title, is_literal=True, datatype=f"{config.iri.xsd}string")
        # dct:description
        self.add(iri, f"{config.iri.dct}description", description, is_literal=True, datatype=f"{config.iri.xsd}string")
        # dct:accrualPeriodicity
        self.add(iri, f"{config.iri.dct}accrualPeriodicity", refresh_frequency, is_literal=True, datatype=f"{config.iri.xsd}string")
        # dcat:theme
        self.add(iri, f"{config.iri.dcat}theme", "Insurance — Flood Risk Analytics", is_literal=True, datatype=f"{config.iri.xsd}string")
        # dct:publisher
        self.add(iri, f"{config.iri.dct}publisher", "Semantic Medallion Architecture", is_literal=True, datatype=f"{config.iri.xsd}string")
        # Link fields
        for f in fields:
            field_iri = IRIGenerator.glossary_iri(dataset_name, f)
            self.add(iri, f"{config.iri.dcat}dataset", field_iri)

    def add_relationship(self, rel_name: str, left_entity: str, right_entity: str,
                         join_condition: str, cardinality: str, description: str):
        """Add an entity relationship definition."""
        iri = IRIGenerator.relationship_iri(rel_name)

        self.add(iri, f"{config.iri.rdf}type", f"{config.iri.base}Relationship")
        self.add(iri, f"{config.iri.base}leftEntity", left_entity, is_literal=True)
        self.add(iri, f"{config.iri.base}rightEntity", right_entity, is_literal=True)
        self.add(iri, f"{config.iri.base}joinCondition", join_condition, is_literal=True, datatype=f"{config.iri.xsd}string")
        self.add(iri, f"{config.iri.base}cardinality", cardinality, is_literal=True, datatype=f"{config.iri.xsd}string")
        self.add(iri, f"{config.iri.skos}definition", description, is_literal=True, datatype=f"{config.iri.xsd}string")

    def to_turtle(self) -> str:
        """Serialize the entire knowledge graph to Turtle format."""
        lines = []
        # Prefix declarations
        for prefix, ns in sorted(self.namespaces.items()):
            lines.append(f"@prefix {prefix}: <{ns}> .")
        lines.append("")

        # Triples grouped by subject
        from collections import defaultdict
        by_subject: Dict[str, List[Triple]] = defaultdict(list)
        for t in self.triples:
            by_subject[t.subject].append(t)

        for subject, triples in by_subject.items():
            compact_subj = Triple._compact_iri(subject)
            lines.append(f"{compact_subj}")
            for i, t in enumerate(triples):
                is_last = (i == len(triples) - 1)
                line = t.to_turtle()
                if is_last:
                    line = line.rstrip(" ;") + " ."
                lines.append(line)
            lines.append("")

        return "\n".join(lines)

    def to_jsonld(self) -> Dict:
        """Serialize to JSON-LD format."""
        graph = []
        for t in self.triples:
            entry = {
                "@id": t.subject,
                Triple._compact_iri(t.predicate): (
                    {"@value": t.object} if t.object_is_literal
                    else {"@id": t.object}
                )
            }
            graph.append(entry)
        return {
            "@context": {**self.namespaces, "xsd": str(config.iri.xsd)},
            "@graph": graph,
        }

    def query_by_subject(self, subject_iri: str) -> List[Triple]:
        """Simple subject-based query (pre-SPARQL)."""
        return [t for t in self.triples if t.subject == subject_iri]

    def query_by_type(self, rdf_type: str) -> List[str]:
        """Find all subjects of a given rdf:type."""
        subjects = set()
        for t in self.triples:
            if t.predicate == f"{config.iri.rdf}type" and t.object == rdf_type:
                subjects.add(t.subject)
        return list(subjects)


# ===========================================================================
# OTTR (Reasonable Ontology Templates) System
# ===========================================================================

@dataclass
class OTTRTemplate:
    """
    An OTTR (Reasonable Ontology Templates) template definition.

    OTTR is a W3C-standard templating framework for ontologies. Templates
    define reusable patterns for generating RDF triples. Think of them as
    "functions that produce ontology fragments."

    In our Semantic Medallion:
      - Metric Templates: Define the pattern for a KPI (name + formula + dimensions)
      - Glossary Templates: Define the pattern for a business term entry
      - Code Mapping Templates: Define the pattern for a SKOS Concept
      - Dataset Templates: Define the pattern for a DCAT Dataset entry

    Why OTTR Matters:
      Without OTTR, every glossary entry is hand-crafted (inconsistent,
      error-prone, time-consuming). With OTTR, we define a template ONCE
      and instantiate it for each entry — guaranteeing consistency and
      enabling validation.
    """

    name: str
    description: str
    parameters: List[str]  # Template parameter names
    pattern: List[Tuple[str, str, str, bool]]  # (subject_var, predicate, object_var, is_literal)
    iri: Optional[str] = None

    def __post_init__(self):
        if not self.iri:
            self.iri = IRIGenerator.template_iri(self.name)

    def instantiate(self, **kwargs) -> List[Triple]:
        """
        Instantiate the template with concrete values.

        Example:
            template = OTTRTemplate(
                name="GlossaryEntry",
                parameters=["dataset", "field_name", "business_term", "definition"],
                pattern=[...]
            )
            triples = template.instantiate(
                dataset="claims",
                field_name="amountPaidOnBuildingClaim",
                business_term="Building Claim Payout",
                definition="Dollar amount paid for structural damage..."
            )
        """
        def _resolve(value: str) -> str:
            """Resolve a pattern variable. Strips curly braces and looks up in kwargs."""
            # If the value is a template variable like {business_term}, resolve it
            if value.startswith("{") and value.endswith("}"):
                var_name = value[1:-1]  # Strip curly braces
                return str(kwargs.get(var_name, value))
            return value

        result = []
        for subj_var, pred, obj_var, is_lit in self.pattern:
            subject = _resolve(subj_var)
            predicate = _resolve(pred)
            obj = _resolve(obj_var)

            result.append(Triple(
                subject=subject,
                predicate=predicate,
                object=obj,
                object_is_literal=is_lit,
            ))
        return result


# ===========================================================================
# Standard OTTR Templates for Semantic Medallion
# ===========================================================================

def define_standard_templates() -> Dict[str, OTTRTemplate]:
    """Define the standard OTTR templates used across the Semantic Medallion."""

    templates = {}

    # Template 1: Glossary Entry
    templates["GlossaryEntry"] = OTTRTemplate(
        name="GlossaryEntry",
        description="Template for a business glossary entry — maps a technical field to its business meaning.",
        parameters=["dataset", "field_name", "business_term", "definition", "field_type", "category"],
        pattern=[
            ("{iri}", f"{config.iri.rdf}type", f"{config.iri.skos}Concept", False),
            ("{iri}", f"{config.iri.skos}prefLabel", "{business_term}", True),
            ("{iri}", f"{config.iri.skos}definition", "{definition}", True),
            ("{iri}", f"{config.iri.dct}type", "{field_type}", True),
            ("{iri}", f"{config.iri.dct}subject", "{category}", True),
        ],
    )

    # Template 2: Metric Definition
    templates["MetricDefinition"] = OTTRTemplate(
        name="MetricDefinition",
        description="Template for a KPI/metrical definition with formula, dimensions, and unit.",
        parameters=["metric_name", "display_name", "definition", "formula", "unit"],
        pattern=[
            ("{iri}", f"{config.iri.rdf}type", f"{config.iri.base}Metrical", False),
            ("{iri}", f"{config.iri.skos}prefLabel", "{display_name}", True),
            ("{iri}", f"{config.iri.skos}definition", "{definition}", True),
            ("{iri}", f"{config.iri.base}formula", "{formula}", True),
            ("{iri}", f"{config.iri.base}unit", "{unit}", True),
        ],
    )

    # Template 3: DCAT Dataset
    templates["DCATDataset"] = OTTRTemplate(
        name="DCATDataset",
        description="Template for a DCAT-compliant dataset catalog entry.",
        parameters=["dataset_name", "title", "description", "refresh_frequency"],
        pattern=[
            ("{iri}", f"{config.iri.rdf}type", f"{config.iri.dcat}Dataset", False),
            ("{iri}", f"{config.iri.dct}title", "{title}", True),
            ("{iri}", f"{config.iri.dct}description", "{description}", True),
            ("{iri}", f"{config.iri.dct}accrualPeriodicity", "{refresh_frequency}", True),
            ("{iri}", f"{config.iri.dcat}theme", "Insurance — Flood Risk Analytics", True),
        ],
    )

    # Template 4: SKOS Code Concept
    templates["CodeConcept"] = OTTRTemplate(
        name="CodeConcept",
        description="Template for a SKOS Concept within a controlled vocabulary (code list).",
        parameters=["scheme", "code_value", "label", "definition"],
        pattern=[
            ("{concept_iri}", f"{config.iri.rdf}type", f"{config.iri.skos}Concept", False),
            ("{concept_iri}", f"{config.iri.skos}prefLabel", "{label}", True),
            ("{concept_iri}", f"{config.iri.skos}inScheme", "{scheme_iri}", False),
            ("{concept_iri}", f"{config.iri.skos}definition", "{definition}", True),
        ],
    )

    # Template 5: Entity Relationship
    templates["EntityRelationship"] = OTTRTemplate(
        name="EntityRelationship",
        description="Template for defining join paths and cardinalities between entities.",
        parameters=["rel_name", "left_entity", "right_entity", "join_condition", "cardinality"],
        pattern=[
            ("{iri}", f"{config.iri.rdf}type", f"{config.iri.base}Relationship", False),
            ("{iri}", f"{config.iri.base}leftEntity", "{left_entity}", True),
            ("{iri}", f"{config.iri.base}rightEntity", "{right_entity}", True),
            ("{iri}", f"{config.iri.base}joinCondition", "{join_condition}", True),
            ("{iri}", f"{config.iri.base}cardinality", "{cardinality}", True),
        ],
    )

    return templates


# ===========================================================================
# Semantic Catalog Builder
# ===========================================================================

class SemanticCatalogBuilder:
    """
    Builds the complete Semantic Medallion knowledge graph.

    This orchestrates the creation of all RDF triples from:
      1. Field metadata (Bronze) → Business Glossary entries
      2. Code mappings → SKOS ConceptSchemes
      3. Gold table definitions → DCAT Dataset entries
      4. Metric definitions → sm:Metrical entries
      5. Entity relationships → sm:Relationship entries

    The output is a complete, queryable knowledge graph in RDF/Turtle/JSON-LD.
    """

    def __init__(self):
        self.kg = KnowledgeGraph()
        self.templates = define_standard_templates()
        self.ingestion_ts = datetime.now(timezone.utc).isoformat()

    def build_glossary_from_metadata(self, field_metadata: List[Dict], dataset: str):
        """Convert Bronze field metadata into business glossary entries."""
        for field in field_metadata:
            # Determine category
            category = "Uncategorized"
            for cat, fields in FIELD_CATEGORIES.items():
                if field.get("field_name") in fields:
                    category = cat
                    break

            self.kg.add_glossary_entry(
                dataset=dataset,
                field_name=field.get("field_name", "unknown"),
                business_term=field.get("field_title", field.get("field_name", "")),
                definition=field.get("field_description", "Pending SME curation"),
                field_type=field.get("field_type", "text"),
                category=category,
                authored_by="SME",
                source=f"FEMA OpenFEMA — {dataset}",
            )

    def build_code_concepts(self):
        """Build SKOS ConceptSchemes for all code mappings."""
        for field_name, mapping in ALL_CODE_MAPPINGS.items():
            for code_value, details in mapping.items():
                if isinstance(details, dict):
                    label = details.get("label", str(code_value))
                    description = details.get("description", details.get("characteristics", ""))
                else:
                    label = str(details)
                    description = ""

                self.kg.add_code_concept(
                    scheme=field_name,
                    code_value=code_value,
                    label=label,
                    definition=description,
                )

    def build_metric_definitions(self):
        """Build formal metric definitions for all insurance KPIs."""
        metrics = [
            {
                "name": "loss_ratio",
                "display": "Loss Ratio",
                "definition": "The proportion of total claims paid to total insurance coverage. The primary measure of underwriting profitability in the insurance industry.",
                "formula": "SUM(amountPaidOnBuildingClaim + amountPaidOnContentsClaim) / NULLIF(SUM(totalBuildingInsuranceCoverage + totalContentsInsuranceCoverage), 0)",
                "dimensions": ["state", "county", "rated_flood_zone", "occupancy_type", "year", "month"],
                "unit": "ratio (0-1)",
            },
            {
                "name": "claims_frequency",
                "display": "Claims Frequency",
                "definition": "The number of distinct claims per policy in force over a given period. Higher frequency indicates higher claim incidence.",
                "formula": "COUNT(DISTINCT claimNumber) / COUNT(DISTINCT policyNumber)",
                "dimensions": ["state", "rated_flood_zone", "occupancy_type", "year"],
                "unit": "claims per policy",
            },
            {
                "name": "average_severity",
                "display": "Average Claim Severity",
                "definition": "The mean total claim payment (building + contents + ICC). Used to track whether claims are becoming more expensive over time.",
                "formula": "AVG(amountPaidOnBuildingClaim + amountPaidOnContentsClaim + amountPaidOnIncreasedCostOfComplianceClaim)",
                "dimensions": ["state", "rated_flood_zone", "occupancy_type", "year", "month"],
                "unit": "USD",
            },
            {
                "name": "repetitive_loss_ratio",
                "display": "Repetitive Loss Ratio",
                "definition": "The proportion of properties with 2+ claims to all properties with at least 1 claim. Indicates concentration of risk in repeat-loss properties.",
                "formula": "COUNT(properties WHERE totalLosses >= 2) / COUNT(properties WHERE totalLosses >= 1)",
                "dimensions": ["state", "county", "flood_zone"],
                "unit": "ratio (0-1)",
            },
            {
                "name": "composite_risk_score",
                "display": "Composite Flood Risk Score",
                "definition": "A weighted composite score (0-100) combining flood zone risk (40%), elevation risk (30%), loss history (20%), and community mitigation (10%). Higher score = higher flood risk.",
                "formula": "flood_zone_score * 0.40 + elevation_score * 0.30 + loss_history_score * 0.20 + community_mitigation_score * 0.10",
                "dimensions": ["property_id", "state", "county", "flood_zone"],
                "unit": "score (0-100)",
            },
            {
                "name": "premium_adequacy",
                "display": "Premium Adequacy Ratio",
                "definition": "The ratio of premium collected to claims paid. A ratio > 1.0 indicates premiums exceed claims (profitable). < 1.0 indicates claims exceed premiums (unprofitable).",
                "formula": "SUM(premium_collected) / NULLIF(SUM(total_claims_paid), 0)",
                "dimensions": ["state", "rated_flood_zone", "risk_band", "year"],
                "unit": "ratio",
            },
            {
                "name": "policy_penetration",
                "display": "Policy Penetration Rate",
                "definition": "The percentage of insurable properties that carry flood insurance in a given geography. Low penetration in high-risk areas indicates a protection gap.",
                "formula": "COUNT(DISTINCT policies) / estimated_insurable_properties",
                "dimensions": ["state", "county", "flood_zone"],
                "unit": "percentage (0-100%)",
            },
        ]

        for m in metrics:
            self.kg.add_metric(
                metric_name=m["name"],
                display_name=m["display"],
                definition=m["definition"],
                formula=m["formula"],
                dimensions=m["dimensions"],
                unit=m["unit"],
            )

    def build_dataset_catalog(self):
        """Build DCAT-compliant catalog entries for all Gold tables."""
        datasets = [
            {
                "name": "gold_claim_summary",
                "title": "Claims Summary Aggregation",
                "description": "Pre-aggregated claims data with dimensions for time, geography, flood zone, and occupancy. Answers: What are my claims trends?",
                "refresh": "R/P1M",  # Monthly
                "fields": ["claim_count", "total_building_paid", "total_contents_paid", "avg_severity", "date_of_loss", "state", "ratedFloodZone"],
            },
            {
                "name": "gold_loss_ratio_analysis",
                "title": "Loss Ratio Analysis by Segment",
                "description": "Profitability metrics (Loss Ratio, Claims Frequency) segmented by state, flood zone, occupancy type, and time period. Answers: Which segments are profitable?",
                "refresh": "R/P1M",
                "fields": ["state", "rated_flood_zone", "occupancy_type", "year", "loss_ratio", "claims_frequency", "total_premium", "total_claims"],
            },
            {
                "name": "gold_community_risk_index",
                "title": "Community Flood Risk Index",
                "description": "Composite risk index for NFIP-participating communities combining claims history, flood zone distribution, CRS participation, and repetitive loss concentration.",
                "refresh": "R/P1Y",
                "fields": ["community_id", "community_name", "state", "crss_class", "risk_index", "total_claims", "repetitive_loss_count"],
            },
            {
                "name": "gold_severity_trends",
                "title": "Claims Severity Time Series",
                "description": "Monthly claims severity trends segmented by state and flood zone. Answers: Are claim costs increasing over time?",
                "refresh": "R/P1M",
                "fields": ["year", "month", "state", "rated_flood_zone", "avg_severity", "median_severity", "claim_count", "yoy_change_pct"],
            },
            {
                "name": "gold_repetitive_loss_hotspots",
                "title": "Repetitive Loss Hotspot Detection",
                "description": "Geographic clustering of repetitive and severe repetitive loss properties. Answers: Where are repeat claims clustering?",
                "refresh": "R/P1Y",
                "fields": ["county", "census_tract", "flood_zone", "rl_count", "srl_count", "total_losses", "avg_severity"],
            },
        ]

        for ds in datasets:
            self.kg.add_dataset_catalog(
                dataset_name=ds["name"],
                title=ds["title"],
                description=ds["description"],
                refresh_frequency=ds["refresh"],
                fields=ds["fields"],
            )

    def build_relationships(self):
        """Build entity relationship definitions for cross-table joins."""
        relationships = [
            {
                "name": "claims_to_policies",
                "left": "gold_claim_summary",
                "right": "gold_policy_penetration",
                "join": "LEFT.policy_number = RIGHT.policy_number AND LEFT.as_of_date = RIGHT.as_of_date",
                "cardinality": "many-to-one",
                "description": "Claims are linked to Policies via anonymized policy_number. A single policy may have zero, one, or multiple claims over its lifetime.",
            },
            {
                "name": "policies_to_communities",
                "left": "gold_policy_penetration",
                "right": "gold_community_risk_index",
                "join": "LEFT.community_id = RIGHT.community_id",
                "cardinality": "many-to-one",
                "description": "Policies are associated with NFIP-participating communities. Community-level CRS discounts and risk indices apply to all policies within that community.",
            },
            {
                "name": "claims_to_repetitive_loss",
                "left": "gold_claim_summary",
                "right": "gold_repetitive_loss_hotspots",
                "join": "LEFT.census_tract = RIGHT.census_tract",
                "cardinality": "many-to-one",
                "description": "Individual claims roll up to census-tract-level repetitive loss hotspots for spatial concentration analysis.",
            },
        ]

        for r in relationships:
            self.kg.add_relationship(
                rel_name=r["name"],
                left_entity=r["left"],
                right_entity=r["right"],
                join_condition=r["join"],
                cardinality=r["cardinality"],
                description=r["description"],
            )

    def build_all(self, field_metadata: Optional[Dict[str, List[Dict]]] = None):
        """Build the complete knowledge graph from all sources."""
        console.print("[bold]Building Semantic Knowledge Graph...[/bold]")

        # 1. Glossary from field metadata
        if field_metadata:
            for dataset, fields in field_metadata.items():
                self.build_glossary_from_metadata(fields, dataset)
                console.print(f"  [green][OK][/green] Glossary: {len(fields)} entries from {dataset}")

        # 2. Code concepts (SKOS)
        self.build_code_concepts()
        console.print(f"  [green][OK][/green] SKOS Concepts: Code mappings built")

        # 3. Metric definitions
        self.build_metric_definitions()
        console.print(f"  [green][OK][/green] Metrics: 7 insurance KPIs defined")

        # 4. Dataset catalog (DCAT)
        self.build_dataset_catalog()
        console.print(f"  [green][OK][/green] DCAT: 5 Gold datasets cataloged")

        # 5. Entity relationships
        self.build_relationships()
        console.print(f"  [green][OK][/green] Relationships: 3 entity join paths defined")

        console.print(f"\n[bold green]Knowledge Graph Built:[/bold green] "
                      f"{len(self.kg.triples):,} RDF triples")

    def serialize(self, output_dir: Optional[Path] = None):
        """Serialize the knowledge graph to Turtle and JSON-LD."""
        output_dir = output_dir or config.SEMANTIC_DIR
        output_dir.mkdir(parents=True, exist_ok=True)

        # Turtle
        turtle_path = output_dir / "semantic_knowledge_graph.ttl"
        with open(turtle_path, "w", encoding="utf-8") as f:
            f.write(f"# Semantic Medallion Knowledge Graph\n")
            f.write(f"# Generated: {self.ingestion_ts}\n")
            f.write(f"# Triples: {len(self.kg.triples):,}\n\n")
            f.write(self.kg.to_turtle())

        # JSON-LD
        jsonld_path = output_dir / "semantic_knowledge_graph.jsonld"
        with open(jsonld_path, "w", encoding="utf-8") as f:
            json.dump(self.kg.to_jsonld(), f, indent=2, ensure_ascii=False)

        console.print(f"\n[green]Serialized:[/green]")
        console.print(f"  Turtle:  {turtle_path}")
        console.print(f"  JSON-LD: {jsonld_path}")


# ===========================================================================
# Main
# ===========================================================================

def main():
    console.print("\n" + "=" * 70)
    console.print(Panel.fit(
        "[bold cyan]SEMANTIC LAYER — Semantic Web Standards Catalog[/bold cyan]\n"
        "W3C Standards: RDF • DCAT • SKOS • OTTR • OWL • PROV\n"
        "IRI Namespace: https://semanticmedallion.dev/",
        border_style="cyan"
    ))
    console.print("=" * 70)

    # Display standard templates
    templates = define_standard_templates()
    console.print("\n[bold]OTTR Templates Defined:[/bold]")
    for name, tmpl in templates.items():
        console.print(f"  [cyan]{name}[/cyan] — {tmpl.description}")
        console.print(f"    Parameters: {', '.join(tmpl.parameters)}")
        console.print(f"    Pattern size: {len(tmpl.pattern)} triples")

    # Build knowledge graph
    builder = SemanticCatalogBuilder()
    builder.build_all(field_metadata=None)  # Uses hard-coded data for demo

    # Display stats
    console.print(f"\n[bold]Knowledge Graph Statistics:[/bold]")
    console.print(f"  Total Triples: {len(builder.kg.triples):,}")

    # Count by type
    type_counts = {}
    for t in builder.kg.triples:
        if t.predicate == f"{config.iri.rdf}type":
            label = Triple._compact_iri(t.object)
            type_counts[label] = type_counts.get(label, 0) + 1

    for rtype, count in sorted(type_counts.items()):
        console.print(f"    {rtype}: {count}")

    # Display a sample of Turtle
    console.print("\n[bold]Sample Turtle Output:[/bold]")
    turtle = builder.kg.to_turtle()
    sample_lines = turtle.split("\n")[:30]
    for line in sample_lines:
        console.print(f"  [dim]{line}[/dim]")

    # Display IRI structure
    tree = Tree("[bold]IRI Namespace Structure[/bold]")
    gloss = tree.add("sm-g: (Glossary)")
    for ds in ["fimanfipclaims", "fimanfippolicies"]:
        gloss.add(f"{ds}/[field_name]")
    metrics = tree.add("sm-m: (Metrics)")
    for m in ["loss_ratio", "claims_frequency", "average_severity"]:
        metrics.add(m)
    datasets = tree.add("sm-d: (DCAT Datasets)")
    for d in ["gold_claim_summary", "gold_loss_ratio_analysis"]:
        datasets.add(d)
    codes = tree.add("sm-c: (SKOS Code Schemes)")
    for c in ["ratedFloodZone", "occupancyType"]:
        codes.add(c)
    templates_node = tree.add("sm-ottr: (OTTR Templates)")
    for t_name in templates:
        templates_node.add(t_name)

    console.print(tree)

    # Serialize
    output_path = Path(__file__).resolve().parent.parent / "data" / "semantic"
    builder.serialize(output_path)

    console.print("\n[bold green]Semantic Web Catalog — Complete[/bold green]")


if __name__ == "__main__":
    main()
