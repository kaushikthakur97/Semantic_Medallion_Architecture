"""
=============================================================================
TESTS — Semantic Layer (RDF, SKOS, DCAT, OTTR, IRI)
=============================================================================

Tests for the W3C Semantic Web standards integration: RDF triple store,
IRI generation, OTTR templates, SKOS concepts, DCAT cataloging.

Run with: pytest tests/test_semantic_layer.py -v
=============================================================================
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from config.settings import config
from semantic.semantic_web_catalog import (
    Triple, KnowledgeGraph, IRIGenerator, OTTRTemplate,
    SemanticCatalogBuilder, define_standard_templates
)


# ---------------------------------------------------------------------------
# IRI Generator Tests
# ---------------------------------------------------------------------------

class TestIRIGenerator:
    """Tests for W3C-compliant IRI generation."""

    def test_glossary_iri(self):
        iri = IRIGenerator.glossary_iri("claims", "amountPaidOnBuildingClaim")
        assert iri.startswith(config.iri.glossary)
        assert "claims" in iri
        assert "amountPaidOnBuildingClaim" in iri

    def test_metric_iri(self):
        iri = IRIGenerator.metric_iri("loss_ratio")
        assert iri.startswith(config.iri.metrics)
        assert "loss_ratio" in iri

    def test_relationship_iri(self):
        iri = IRIGenerator.relationship_iri("claims_to_policies")
        assert iri.startswith(config.iri.relationships)
        assert "claims_to_policies" in iri

    def test_dataset_iri(self):
        iri = IRIGenerator.dataset_iri("gold_claim_summary")
        assert iri.startswith(config.iri.datasets)
        assert "gold_claim_summary" in iri

    def test_code_iri(self):
        iri = IRIGenerator.code_iri("ratedFloodZone", "VE")
        assert iri.startswith(config.iri.codes)
        assert "ratedfloodzone" in iri.lower()
        assert "VE" in iri  # Code values preserve case

    def test_template_iri(self):
        iri = IRIGenerator.template_iri("GlossaryEntry")
        assert iri.startswith(config.iri.templates)
        assert "glossaryentry" in iri.lower()

    def test_iris_are_unique(self):
        """Different entity types should have different IRIs."""
        g_iri = IRIGenerator.glossary_iri("claims", "field1")
        m_iri = IRIGenerator.metric_iri("field1")
        assert g_iri != m_iri

    def test_spaces_replaced_in_iri(self):
        iri = IRIGenerator.glossary_iri("claims", "field with spaces")
        assert " " not in iri


# ---------------------------------------------------------------------------
# RDF Triple Tests
# ---------------------------------------------------------------------------

class TestTriple:
    """Tests for RDF Triple data model."""

    def test_ntriples_serialization(self):
        t = Triple(
            subject="https://semanticmedallion.dev/glossary/claims/test",
            predicate="http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
            object="http://www.w3.org/2004/02/skos/core#Concept",
            object_is_literal=False
        )
        nt = t.to_ntriples()
        assert "<" in nt
        assert ">" in nt
        assert " ." in nt

    def test_ntriples_with_literal(self):
        t = Triple(
            subject="https://semanticmedallion.dev/glossary/claims/test",
            predicate="http://www.w3.org/2004/02/skos/core#prefLabel",
            object="Building Claim Payout",
            object_is_literal=True,
            datatype="http://www.w3.org/2001/XMLSchema#string"
        )
        nt = t.to_ntriples()
        assert "Building Claim Payout" in nt
        assert "^^" in nt

    def test_turtle_compaction(self):
        t = Triple(
            subject=config.iri.glossary + "claims/test",
            predicate=config.iri.rdf + "type",
            object=config.iri.skos + "Concept",
            object_is_literal=False
        )
        tt = t.to_turtle()
        assert "sm-g:" in tt
        assert "rdf:" in tt
        assert "skos:" in tt

    def test_compact_iri_fallback(self):
        """Unknown namespace should keep angle brackets."""
        result = Triple._compact_iri("http://unknown.example.com/resource")
        assert result.startswith("<")
        assert result.endswith(">")


# ---------------------------------------------------------------------------
# Knowledge Graph Tests
# ---------------------------------------------------------------------------

class TestKnowledgeGraph:
    """Tests for the RDF Knowledge Graph in-memory triple store."""

    def test_add_triple(self):
        kg = KnowledgeGraph()
        kg.add("subj", "pred", "obj")
        assert len(kg.triples) == 1
        assert kg.triples[0].subject == "subj"

    def test_add_glossary_entry(self):
        kg = KnowledgeGraph()
        kg.add_glossary_entry(
            dataset="claims", field_name="testField",
            business_term="Test Term", definition="A test definition",
            field_type="text", category="Testing"
        )
        assert len(kg.triples) > 0
        # Verify key triples exist
        types = [t for t in kg.triples if t.predicate.endswith("#type")]
        assert len(types) > 0

    def test_query_by_subject(self):
        kg = KnowledgeGraph()
        iri = IRIGenerator.glossary_iri("claims", "test")
        kg.add(iri, config.iri.rdf + "type", config.iri.skos + "Concept")
        kg.add(iri, config.iri.skos + "prefLabel", "Test Label", is_literal=True)

        results = kg.query_by_subject(iri)
        assert len(results) == 2

    def test_query_by_type(self):
        kg = KnowledgeGraph()
        kg.add_glossary_entry("claims", "field1", "Term 1", "Def 1", "text", "Cat")
        kg.add_glossary_entry("claims", "field2", "Term 2", "Def 2", "text", "Cat")

        concepts = kg.query_by_type(config.iri.skos + "Concept")
        assert len(concepts) == 2

    def test_turtle_serialization(self):
        kg = KnowledgeGraph()
        kg.add_glossary_entry("claims", "test", "Test", "Definition", "text", "Cat")
        turtle = kg.to_turtle()

        assert "@prefix" in turtle
        assert "sm-g:" in turtle or "<" in turtle
        assert "skos:" in turtle or "http" in turtle

    def test_jsonld_serialization(self):
        kg = KnowledgeGraph()
        kg.add_glossary_entry("claims", "test", "Test", "Definition", "text", "Cat")
        jsonld = kg.to_jsonld()

        assert "@context" in jsonld
        assert "@graph" in jsonld
        assert len(jsonld["@graph"]) > 0

    def test_add_metric(self):
        kg = KnowledgeGraph()
        kg.add_metric(
            "test_metric", "Test Metric",
            "A test metric definition",
            "SUM(field) / COUNT(field)",
            ["state", "year"], "USD"
        )
        assert len(kg.triples) > 0
        # Verify metric type
        metric_types = kg.query_by_type(config.iri.base + "Metrical")
        assert len(metric_types) == 1

    def test_add_dataset_catalog(self):
        kg = KnowledgeGraph()
        kg.add_dataset_catalog(
            "gold_test", "Test Dataset", "A test dataset",
            "R/P1M", ["field1", "field2"]
        )
        datasets = kg.query_by_type(config.iri.dcat + "Dataset")
        assert len(datasets) == 1

    def test_add_relationship(self):
        kg = KnowledgeGraph()
        kg.add_relationship(
            "test_rel", "gold_a", "gold_b",
            "a.id = b.id", "one-to-one", "Test join path"
        )
        rel_types = kg.query_by_type(config.iri.base + "Relationship")
        assert len(rel_types) == 1

    def test_add_code_concept(self):
        kg = KnowledgeGraph()
        kg.add_code_concept("testScheme", "CODE1", "Test Code", "A test code meaning")
        concepts = kg.query_by_type(config.iri.skos + "Concept")
        assert len(concepts) >= 1


# ---------------------------------------------------------------------------
# OTTR Template Tests
# ---------------------------------------------------------------------------

class TestOTTRTemplate:
    """Tests for OTTR (Reasonable Ontology Templates)."""

    def test_instantiate_glossary_entry(self):
        template = OTTRTemplate(
            name="GlossaryEntry",
            description="Test template",
            parameters=["dataset", "field_name", "business_term", "definition", "field_type", "category"],
            pattern=[
                ("{iri}", f"{config.iri.rdf}type", f"{config.iri.skos}Concept", False),
                ("{iri}", f"{config.iri.skos}prefLabel", "{business_term}", True),
                ("{iri}", f"{config.iri.skos}definition", "{definition}", True),
            ],
        )
        triples = template.instantiate(
            dataset="claims", field_name="test",
            business_term="Test Term", definition="A test definition",
            field_type="text", category="Testing",
            iri=IRIGenerator.glossary_iri("claims", "test"),
        )
        assert len(triples) == 3
        # Second triple should contain the business term
        assert triples[1].object == "Test Term"

    def test_standard_templates_defined(self):
        templates = define_standard_templates()
        assert "GlossaryEntry" in templates
        assert "MetricDefinition" in templates
        assert "DCATDataset" in templates
        assert "CodeConcept" in templates
        assert "EntityRelationship" in templates
        assert len(templates) == 5

    def test_all_templates_have_iri(self):
        templates = define_standard_templates()
        for name, tmpl in templates.items():
            assert tmpl.iri is not None, f"Template {name} missing IRI"
            assert tmpl.iri.startswith(config.iri.templates)

    def test_metric_template_has_formula(self):
        templates = define_standard_templates()
        metric_tmpl = templates["MetricDefinition"]
        assert "formula" in metric_tmpl.parameters

    def test_dataset_template_has_refresh(self):
        templates = define_standard_templates()
        dcat_tmpl = templates["DCATDataset"]
        assert "refresh_frequency" in dcat_tmpl.parameters


# ---------------------------------------------------------------------------
# SemanticCatalogBuilder Tests
# ---------------------------------------------------------------------------

class TestSemanticCatalogBuilder:
    """Tests for the semantic catalog builder."""

    def test_build_metrics(self):
        builder = SemanticCatalogBuilder()
        builder.build_metric_definitions()
        assert len(builder.kg.triples) > 0
        # Should have defined 7 metrics
        metrics = builder.kg.query_by_type(config.iri.base + "Metrical")
        assert len(metrics) == 7

    def test_build_dataset_catalog(self):
        builder = SemanticCatalogBuilder()
        builder.build_dataset_catalog()
        datasets = builder.kg.query_by_type(config.iri.dcat + "Dataset")
        assert len(datasets) >= 4  # At least 4 Gold tables cataloged

    def test_build_relationships(self):
        builder = SemanticCatalogBuilder()
        builder.build_relationships()
        rels = builder.kg.query_by_type(config.iri.base + "Relationship")
        assert len(rels) == 3  # 3 entity relationships defined

    def test_build_code_concepts(self):
        builder = SemanticCatalogBuilder()
        builder.build_code_concepts()
        # Should create concepts from code mappings
        concepts = builder.kg.query_by_type(config.iri.skos + "Concept")
        assert len(concepts) > 0

    def test_build_glossary_from_metadata(self):
        builder = SemanticCatalogBuilder()
        sample_fields = [
            {"field_name": "testField", "field_title": "Test Field",
             "field_description": "A test field for unit testing",
             "field_type": "text"},
        ]
        builder.build_glossary_from_metadata(sample_fields, "claims")
        concepts = builder.kg.query_by_type(config.iri.skos + "Concept")
        assert len(concepts) >= 1

    def test_build_all(self):
        builder = SemanticCatalogBuilder()
        # Build with None metadata (uses built-in data)
        builder.build_all(field_metadata=None)
        # Should produce a substantial knowledge graph
        assert len(builder.kg.triples) > 500
        # Verify key types exist
        assert len(builder.kg.query_by_type(config.iri.skos + "Concept")) > 0
        assert len(builder.kg.query_by_type(config.iri.dcat + "Dataset")) > 0


# ---------------------------------------------------------------------------
# Run tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
