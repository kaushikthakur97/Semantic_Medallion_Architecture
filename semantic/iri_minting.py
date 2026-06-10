"""
=============================================================================
SEMANTIC LAYER — Centralized IRI Minting (W3C Linked Data Standards)
=============================================================================

Mints globally unique, resolvable IRIs for every semantic entity in the
Semantic Medallion Architecture. Replaces the previous hardcoded IRI
string-concatenation pattern with a centralized, auditable registry.

Principles:
  1. Every entity gets a globally unique IRI — never hand-coded strings.
  2. IRI structure follows W3C Linked Data best practices (slash-based hierarchy).
  3. Namespace prefixes registered once, used consistently everywhere.
  4. Supports bulk minting from metadata (Gold tables, Silver fields, etc.)
  5. Produces both full IRIs and compact CURIEs for human readability.

IRI Structure:
  https://semanticmedallion.dev/{entity_type}/{entity_slug}

Entity types:
  - glossary/   → Business glossary terms (SKOS Concepts)
  - metrics/    → KPI/Metric definitions
  - datasets/   → Gold layer data products (DCAT Datasets)
  - codes/      → Code lists / controlled vocabularies (SKOS ConceptSchemes)
  - relationships/ → Entity join paths
  - templates/  → OTTR template definitions

Usage:
    from semantic.iri_minting import IRIMinter, NAMESPACES

    minter = IRIMinter()
    iri = minter.mint_metric("LossRatio")
    # → "https://semanticmedallion.dev/metrics/LossRatio"

    iri = minter.mint_dataset("gold_claim_summary")
    # → "https://semanticmedallion.dev/datasets/gold_claim_summary"

References:
  - W3C Linked Data: https://www.w3.org/standards/semanticweb/data
  - IRI RFC 3987: https://datatracker.ietf.org/doc/html/rfc3987
  - DCAT: https://www.w3.org/TR/vocab-dcat-3/
  - SKOS: https://www.w3.org/TR/skos-reference/
=============================================================================
"""

from __future__ import annotations

import re
import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple
from enum import Enum


# =============================================================================
# NAMESPACE REGISTRY — Single source of truth for all namespace prefixes
# =============================================================================

NAMESPACES: Dict[str, str] = {
    # W3C Standards
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "dct": "http://purl.org/dc/terms/",
    "dcat": "http://www.w3.org/ns/dcat#",
    "prov": "http://www.w3.org/ns/prov#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "sh": "http://www.w3.org/ns/shacl#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",

    # Semantic Medallion custom namespaces
    "sm": "https://semanticmedallion.dev/",
    "glossary": "https://semanticmedallion.dev/glossary/",
    "metric": "https://semanticmedallion.dev/metrics/",
    "dataset": "https://semanticmedallion.dev/datasets/",
    "code": "https://semanticmedallion.dev/codes/",
    "relationship": "https://semanticmedallion.dev/relationships/",
    "template": "https://semanticmedallion.dev/templates/",
    "document": "https://semanticmedallion.dev/documents/",
    "embedding": "https://semanticmedallion.dev/embeddings/",
}


class EntityType(str, Enum):
    """Semantic entity types — each maps to a namespace."""
    GLOSSARY = "glossary"
    METRIC = "metric"
    DATASET = "dataset"
    CODE = "code"
    RELATIONSHIP = "relationship"
    TEMPLATE = "template"
    DOCUMENT = "document"
    EMBEDDING = "embedding"


ENTITY_NAMESPACE_MAP: Dict[EntityType, str] = {
    EntityType.GLOSSARY: NAMESPACES["glossary"],
    EntityType.METRIC: NAMESPACES["metric"],
    EntityType.DATASET: NAMESPACES["dataset"],
    EntityType.CODE: NAMESPACES["code"],
    EntityType.RELATIONSHIP: NAMESPACES["relationship"],
    EntityType.TEMPLATE: NAMESPACES["template"],
    EntityType.DOCUMENT: NAMESPACES["document"],
    EntityType.EMBEDDING: NAMESPACES["embedding"],
}


# =============================================================================
# SLUG GENERATION — Convert human-readable names to URL-safe IRI slugs
# =============================================================================

def slugify(text: str) -> str:
    """
    Convert a human-readable name to a URL-safe IRI slug.

    Rules:
      - Lowercase
      - Replace spaces/underscores/camelCase boundaries with hyphens
      - Remove special characters
      - Collapse multiple hyphens

    Examples:
      "Loss Ratio" → "loss-ratio"
      "gold_claim_summary" → "gold-claim-summary"
      "ClaimsFrequency" → "claims-frequency"
    """
    # Insert hyphens at camelCase boundaries
    text = re.sub(r'([a-z])([A-Z])', r'\1-\2', text)
    # Replace underscores and spaces with hyphens
    text = text.replace('_', '-').replace(' ', '-')
    # Lowercase
    text = text.lower()
    # Remove anything that isn't alphanumeric or hyphen
    text = re.sub(r'[^a-z0-9\-]', '', text)
    # Collapse multiple hyphens
    text = re.sub(r'-+', '-', text)
    # Strip leading/trailing hyphens
    text = text.strip('-')
    return text


# =============================================================================
# IRI MINTER
# =============================================================================

@dataclass
class MintedIRI:
    """A minted IRI with its components for traceability."""
    full_iri: str
    namespace: str
    local_name: str
    entity_type: EntityType
    curie: str  # Compact URI: prefix:local_name

    def __str__(self) -> str:
        return self.full_iri

    def __hash__(self) -> int:
        return hash(self.full_iri)


class IRIMinter:
    """
    Centralized IRI minting for the Semantic Medallion Architecture.

    Replaces ad-hoc string concatenation throughout the codebase with
    a single, auditable IRI factory. Every minted IRI is tracked in
    the registry for deduplication and cross-reference integrity.

    Usage:
        minter = IRIMinter()

        # Mint from metadata
        iri = minter.mint(EntityType.METRIC, "Loss Ratio")

        # Mint in batch
        iris = minter.mint_batch(EntityType.DATASET, ["claim_summary", "flood_risk"])

        # Lookup existing
        existing = minter.lookup("loss-ratio")
    """

    def __init__(self, base_namespace: str = "https://semanticmedallion.dev/"):
        self.base_namespace = base_namespace.rstrip("/")
        self._registry: Dict[str, MintedIRI] = {}  # slug → MintedIRI
        self._by_full_iri: Dict[str, MintedIRI] = {}
        self._counters: Dict[EntityType, int] = {et: 0 for et in EntityType}

    # -------------------------------------------------------------------------
    # Core Minting
    # -------------------------------------------------------------------------

    def mint(self, entity_type: EntityType, name: str,
             parent_slug: Optional[str] = None) -> MintedIRI:
        """
        Mint a new IRI for a semantic entity.

        Args:
            entity_type: The type of entity (glossary, metric, dataset, etc.)
            name: Human-readable name for the entity
            parent_slug: Optional parent slug for hierarchical IRIs

        Returns:
            MintedIRI with full IRI, namespace, local name, and CURIE

        Raises:
            ValueError: If the entity type is invalid
        """
        slug = slugify(name)

        # Build local name
        if parent_slug:
            local_name = f"{parent_slug}/{slug}"
        else:
            local_name = slug

        # Get namespace
        namespace = ENTITY_NAMESPACE_MAP[entity_type]

        # Build full IRI
        full_iri = f"{namespace}{local_name}"

        # Build CURIE
        curie = f"{entity_type.value}:{local_name}"

        minted = MintedIRI(
            full_iri=full_iri,
            namespace=namespace,
            local_name=local_name,
            entity_type=entity_type,
            curie=curie,
        )

        # Register
        self._registry[slug] = minted
        self._by_full_iri[full_iri] = minted

        return minted

    def mint_batch(self, entity_type: EntityType, names: List[str],
                   parent_slug: Optional[str] = None) -> List[MintedIRI]:
        """Mint IRIs for multiple entities of the same type."""
        return [self.mint(entity_type, name, parent_slug) for name in names]

    # -------------------------------------------------------------------------
    # Convenience Methods
    # -------------------------------------------------------------------------

    def mint_metric(self, name: str) -> MintedIRI:
        """Mint a metric/KPI IRI."""
        return self.mint(EntityType.METRIC, name)

    def mint_dataset(self, name: str) -> MintedIRI:
        """Mint a dataset (Gold table) IRI."""
        return self.mint(EntityType.DATASET, name)

    def mint_glossary(self, name: str) -> MintedIRI:
        """Mint a glossary term IRI."""
        return self.mint(EntityType.GLOSSARY, name)

    def mint_code_scheme(self, scheme_name: str) -> MintedIRI:
        """Mint a code scheme IRI."""
        return self.mint(EntityType.CODE, scheme_name)

    def mint_code_concept(self, scheme_name: str, code_value: str) -> MintedIRI:
        """Mint a code concept IRI within a scheme."""
        scheme_slug = slugify(scheme_name)
        code_slug = slugify(str(code_value))
        return self.mint(EntityType.CODE, f"{scheme_slug}/{code_slug}")

    def mint_relationship(self, source: str, target: str) -> MintedIRI:
        """Mint an entity relationship IRI."""
        slug = f"{slugify(source)}-to-{slugify(target)}"
        return self.mint(EntityType.RELATIONSHIP, slug)

    def mint_document(self, doc_id: str) -> MintedIRI:
        """Mint a document IRI."""
        return self.mint(EntityType.DOCUMENT, doc_id)

    # -------------------------------------------------------------------------
    # Auto-minting from Metadata (the key automation)
    # -------------------------------------------------------------------------

    def mint_from_gold_table_metadata(self, gold_tables: List[Dict[str, str]]) -> List[MintedIRI]:
        """
        Auto-mint dataset IRIs from Gold table metadata.

        This replaces the hand-coded GOLD_TABLE_CATALOG IRI list.
        Each Gold table gets a dcat:Dataset IRI based on its table name.

        Args:
            gold_tables: List of dicts with 'table_name', 'title', 'description'

        Returns:
            List of minted IRIs
        """
        iris = []
        for table in gold_tables:
            name = table.get("table_name", table.get("title", "unknown"))
            iri = self.mint_dataset(name)
            self._counters[EntityType.DATASET] += 1
            iris.append(iri)
        return iris

    def mint_from_silver_field_metadata(self, fields: List[Dict[str, str]]) -> List[MintedIRI]:
        """
        Auto-mint glossary IRIs from Silver layer field metadata.

        Each field becomes a glossary term with a SKOS Concept IRI.

        Args:
            fields: List of dicts with 'field_name', 'field_type', 'description'

        Returns:
            List of minted IRIs
        """
        iris = []
        for field in fields:
            name = field.get("field_name", field.get("name", "unknown"))
            iri = self.mint_glossary(name)
            self._counters[EntityType.GLOSSARY] += 1
            iris.append(iri)
        return iris

    def mint_from_code_mappings(self, code_mappings: Dict[str, Any]) -> List[MintedIRI]:
        """
        Auto-mint code concept IRIs from SME-authored code mappings.

        Each code mapping dict becomes a SKOS ConceptScheme.
        Each key-value pair becomes a SKOS Concept within that scheme.

        Args:
            code_mappings: Dict from config/code_mappings.py

        Returns:
            List of minted IRIs
        """
        iris = []
        for scheme_name, mapping in code_mappings.items():
            if not isinstance(mapping, dict):
                continue

            for code_value, meaning in mapping.items():
                iri = self.mint_code_concept(scheme_name, code_value)
                self._counters[EntityType.CODE] += 1
                iris.append(iri)

        return iris

    # -------------------------------------------------------------------------
    # Lookup & Query
    # -------------------------------------------------------------------------

    def lookup(self, slug: str) -> Optional[MintedIRI]:
        """Look up a minted IRI by its slug."""
        return self._registry.get(slugify(slug))

    def lookup_by_full_iri(self, full_iri: str) -> Optional[MintedIRI]:
        """Look up a minted IRI by its full IRI string."""
        return self._by_full_iri.get(full_iri)

    def get_all(self, entity_type: Optional[EntityType] = None) -> List[MintedIRI]:
        """Get all minted IRIs, optionally filtered by entity type."""
        if entity_type is None:
            return list(self._registry.values())
        return [iri for iri in self._registry.values() if iri.entity_type == entity_type]

    def get_count(self, entity_type: Optional[EntityType] = None) -> int:
        """Get the count of minted IRIs, optionally filtered by type."""
        if entity_type is None:
            return len(self._registry)
        return sum(1 for iri in self._registry.values() if iri.entity_type == entity_type)

    def to_curie(self, full_iri: str) -> Optional[str]:
        """Convert a full IRI to its compact CURIE form."""
        minted = self._by_full_iri.get(full_iri)
        return minted.curie if minted else None

    def to_full_iri(self, curie: str) -> Optional[str]:
        """Convert a CURIE to its full IRI form."""
        if ":" not in curie:
            return None
        prefix, local = curie.split(":", 1)
        namespace = ENTITY_NAMESPACE_MAP.get(prefix)
        if namespace:
            full = f"{namespace}{local}"
            if full in self._by_full_iri:
                return full
        return None

    # -------------------------------------------------------------------------
    # Export
    # -------------------------------------------------------------------------

    def export_registry(self) -> List[Dict[str, str]]:
        """Export the full IRI registry as a list of dicts."""
        return [
            {
                "full_iri": m.full_iri,
                "curie": m.curie,
                "entity_type": m.entity_type.value,
                "namespace": m.namespace,
                "local_name": m.local_name,
            }
            for m in self._registry.values()
        ]

    def stats(self) -> Dict[str, int]:
        """Return statistics about minted IRIs."""
        return {
            "total": len(self._registry),
            **{et.value: self.get_count(et) for et in EntityType},
        }


# =============================================================================
# GLOBAL INSTANCE — Import this everywhere
# =============================================================================

_global_minter: Optional[IRIMinter] = None


def get_iri_minter() -> IRIMinter:
    """Get or create the global IRI minter instance."""
    global _global_minter
    if _global_minter is None:
        _global_minter = IRIMinter()
    return _global_minter


def reset_iri_minter():
    """Reset the global IRI minter (for testing)."""
    global _global_minter
    _global_minter = IRIMinter()
