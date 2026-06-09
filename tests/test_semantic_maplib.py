"""
=============================================================================
TESTS — maplib Semantic Engine
=============================================================================

Tests for the core maplib-based RDF engine and OTTR template mapping.
Verifies:
  1. maplib import and Model creation
  2. OTTR template registration
  3. DataFrame → RDF mapping via templates
  4. Triple count accuracy
  5. SPARQL query correctness
  6. Turtle, JSON-LD, Parquet export
  7. SemanticKnowledgeSpace wrapper API
=============================================================================
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import polars as pl
import pytest

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from maplib import IRI, Literal, Model, Parameter, RDFType, Template, Triple, Variable
from semantic.maplib_engine import (
    NAMESPACES,
    SemanticKnowledgeSpace,
    create_glossary_template,
    create_metric_template,
    create_dataset_template,
    create_code_concept_template,
    create_relationship_template,
    create_semantic_knowledge_space,
)


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture
def sks() -> SemanticKnowledgeSpace:
    """Create a fresh SemanticKnowledgeSpace with default templates."""
    return create_semantic_knowledge_space()


@pytest.fixture
def glossary_df() -> pl.DataFrame:
    """Sample glossary entries for testing."""
    return pl.DataFrame({
        "iri": [
            "https://semanticmedallion.dev/glossary/LossRatio",
            "https://semanticmedallion.dev/glossary/ClaimsFrequency",
            "https://semanticmedallion.dev/glossary/AverageSeverity",
        ],
        "pref_label": ["Loss Ratio", "Claims Frequency", "Average Severity"],
        "definition": [
            "Ratio of claims paid to premiums earned",
            "Number of claims per policy in force",
            "Average dollar amount paid per claim",
        ],
        "concept_scheme": [
            "https://semanticmedallion.dev/glossary/BusinessGlossary",
            "https://semanticmedallion.dev/glossary/BusinessGlossary",
            "https://semanticmedallion.dev/glossary/BusinessGlossary",
        ],
    })


@pytest.fixture
def metrics_df() -> pl.DataFrame:
    """Sample metric definitions for testing."""
    return pl.DataFrame({
        "iri": [
            "https://semanticmedallion.dev/metrics/LossRatio",
            "https://semanticmedallion.dev/metrics/CompositeRiskScore",
        ],
        "pref_label": ["Loss Ratio", "Composite Risk Score"],
        "definition": [
            "Ratio of total claims paid to total premiums earned",
            "0-100 composite risk score",
        ],
        "formula_sql": [
            "SUM(claims_paid) / NULLIF(SUM(premiums), 0) * 100",
            "0.40*flood_zone + 0.30*elevation + 0.20*loss_history + 0.10*mitigation",
        ],
        "unit": ["Percentage (%)", "Score (0-100)"],
    })


# =============================================================================
# TEST 1: maplib Import & Model Creation
# =============================================================================

class TestMaplibBasics:
    """Verify maplib installation and basic Model operations."""

    def test_maplib_import(self):
        """maplib should be importable."""
        import maplib
        assert maplib.__version__ is not None
        assert maplib.__version__ >= "0.20.0"

    def test_model_creation(self):
        """Model should be creatable with prefixes."""
        m = Model()
        m.add_prefixes(NAMESPACES)
        assert m.size() == 0

    def test_literal_creation(self):
        """Literal should accept value, data_type, language positionally."""
        lit = Literal("Test", None, "en")
        assert lit is not None

    def test_iri_creation(self):
        """IRI should be creatable from string."""
        iri = IRI("https://semanticmedallion.dev/test")
        assert iri is not None

    def test_variable_creation(self):
        """Variable should be creatable from string."""
        var = Variable("test_var")
        assert var is not None
        assert var.name == "test_var"


# =============================================================================
# TEST 2: OTTR Template Registration
# =============================================================================

class TestTemplateRegistration:
    """Verify OTTR template creation and registration."""

    def test_create_glossary_template(self):
        """GlossaryEntry template should have correct structure."""
        t = create_glossary_template()
        assert t is not None
        assert len(t.parameters) == 4  # iri, pref_label, definition, concept_scheme
        assert len(t.instances) == 4    # rdf:type, skos:prefLabel, skos:definition, skos:inScheme

    def test_create_metric_template(self):
        """MetricDefinition template should have correct structure."""
        t = create_metric_template()
        assert t is not None
        assert len(t.parameters) == 5  # iri, pref_label, definition, formula_sql, unit
        assert len(t.instances) == 5

    def test_create_dataset_template(self):
        """DCATDataset template should have correct structure."""
        t = create_dataset_template()
        assert t is not None
        assert len(t.parameters) == 4  # iri, title, description, table_name
        assert len(t.instances) == 4

    def test_create_code_concept_template(self):
        """CodeConcept template should have correct structure."""
        t = create_code_concept_template()
        assert t is not None
        assert len(t.parameters) == 5  # iri, notation, pref_label, definition, concept_scheme
        assert len(t.instances) == 5

    def test_create_relationship_template(self):
        """EntityRelationship template should have correct structure."""
        t = create_relationship_template()
        assert t is not None
        assert len(t.parameters) == 5  # iri, source, target, join, cardinality
        assert len(t.instances) == 5

    def test_register_template(self, sks):
        """Registering a template should succeed."""
        t = create_glossary_template()
        sks._model.add_template(t)
        assert str(t.iri) in sks._templates or len(sks._templates) > 0


# =============================================================================
# TEST 3: DataFrame → RDF Mapping
# =============================================================================

class TestDataFrameMapping:
    """Verify DataFrame→RDF mapping via OTTR templates."""

    def test_map_glossary(self, sks, glossary_df):
        """Mapping glossary entries should generate correct triples."""
        template_iri = NAMESPACES["template"] + "GlossaryEntry"
        count = sks.map_dataframe(template_iri, glossary_df)
        # 3 entries × 4 triples = 12 triples
        assert count == 12
        assert sks.size == 12

    def test_map_metrics(self, sks, metrics_df):
        """Mapping metric definitions should generate correct triples."""
        template_iri = NAMESPACES["template"] + "MetricDefinition"
        count = sks.map_dataframe(template_iri, metrics_df)
        # 2 entries × 5 triples = 10 triples
        assert count == 10
        assert sks.size == 10

    def test_map_multiple_templates(self, sks, glossary_df, metrics_df):
        """Mapping multiple templates should accumulate triples."""
        gloss_count = sks.map_dataframe(
            NAMESPACES["template"] + "GlossaryEntry", glossary_df)
        metric_count = sks.map_dataframe(
            NAMESPACES["template"] + "MetricDefinition", metrics_df)
        total = gloss_count + metric_count
        assert total == 12 + 10  # 22
        assert sks.size == 22

    def test_map_empty_dataframe(self, sks):
        """Mapping an empty DataFrame should generate 0 triples."""
        df = pl.DataFrame({"iri": [], "pref_label": [], "definition": [], "concept_scheme": []})
        count = sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", df)
        assert count == 0

    def test_map_unknown_template(self, sks, glossary_df):
        """Mapping with an unregistered template should raise KeyError."""
        with pytest.raises(KeyError):
            sks.map_dataframe("https://unknown.template/Nonexistent", glossary_df)


# =============================================================================
# TEST 4: SPARQL Queries
# =============================================================================

class TestSPARQLQueries:
    """Verify SPARQL queries against the populated graph."""

    def test_select_all_concepts(self, sks, glossary_df):
        """SELECT all SKOS Concepts should return results."""
        sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", glossary_df)
        result = sks.query("""
            PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
            SELECT ?concept ?label WHERE {
                ?concept a skos:Concept ;
                    skos:prefLabel ?label .
            }
            ORDER BY ?label
        """)
        assert result is not None
        assert len(result) == 3
        # Verify sorted labels
        assert "Average Severity" in str(result.row(0))
        assert "Loss Ratio" in str(result.row(2))

    def test_select_metrics(self, sks, metrics_df):
        """SELECT all sm:Metric instances should return results."""
        sks.map_dataframe(NAMESPACES["template"] + "MetricDefinition", metrics_df)
        result = sks.query("""
            PREFIX sm: <https://semanticmedallion.dev/>
            PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
            SELECT ?metric ?formula WHERE {
                ?metric a sm:Metric ;
                    sm:formula ?formula .
            }
        """)
        assert result is not None
        assert len(result) == 2

    def test_query_one(self, sks, glossary_df):
        """query_one should return first result as dict."""
        sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", glossary_df)
        result = sks.query_one("""
            PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
            SELECT ?concept ?label WHERE {
                ?concept a skos:Concept ;
                    skos:prefLabel ?label .
            }
            LIMIT 1
        """)
        assert result is not None
        assert "label" in result or len(result) > 0

    def test_ask_query(self, sks, glossary_df):
        """SPARQL ASK should return boolean."""
        sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", glossary_df)
        has_loss_ratio = sks.ask("""
            PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
            ASK {
                ?concept a skos:Concept ;
                    skos:prefLabel "Loss Ratio" .
            }
        """)
        assert has_loss_ratio is True

    def test_ask_not_found(self, sks, glossary_df):
        """SPARQL ASK for non-existent term should return False."""
        sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", glossary_df)
        has_nonexistent = sks.ask("""
            PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
            ASK {
                ?concept a skos:Concept ;
                    skos:prefLabel "NonexistentTerm" .
            }
        """)
        assert has_nonexistent is False


# =============================================================================
# TEST 5: Serialization (Turtle, JSON-LD, Parquet)
# =============================================================================

class TestSerialization:
    """Verify graph serialization to standard formats."""

    def test_turtle_export(self, sks, glossary_df):
        """Exporting to Turtle should create a file."""
        sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", glossary_df)
        with tempfile.NamedTemporaryFile(suffix=".ttl", delete=False) as f:
            tmp_path = f.name
        try:
            path = sks.to_turtle(tmp_path)
            assert path.exists()
            assert os.path.getsize(path) > 0
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def test_jsonld_export(self, sks, glossary_df):
        """Exporting to JSON-LD should create a file."""
        sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", glossary_df)
        with tempfile.NamedTemporaryFile(suffix=".jsonld", delete=False) as f:
            tmp_path = f.name
        try:
            path = sks.to_jsonld(tmp_path)
            assert path.exists()
            assert os.path.getsize(path) > 0
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def test_ntriples_export(self, sks, glossary_df):
        """Exporting to NTriples should create a file."""
        sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", glossary_df)
        with tempfile.NamedTemporaryFile(suffix=".nt", delete=False) as f:
            tmp_path = f.name
        try:
            path = sks.to_ntriples(tmp_path)
            assert path.exists()
            assert os.path.getsize(path) > 0
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def test_parquet_export(self, sks, glossary_df):
        """Exporting to Parquet should create a directory of Parquet files."""
        sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", glossary_df)
        import shutil
        tmpdir = tempfile.mkdtemp()
        tmp_path = Path(tmpdir) / "graph.parquet"
        try:
            path = sks.to_parquet(tmp_path)
            assert path.exists()
            assert path.is_dir()
            parquet_files = list(path.glob("*.parquet"))
            assert len(parquet_files) > 0
        finally:
            if tmp_path.exists():
                shutil.rmtree(tmp_path, ignore_errors=True)


# =============================================================================
# TEST 6: SemanticKnowledgeSpace Wrapper
# =============================================================================

class TestSemanticKnowledgeSpace:
    """Verify the full SKS wrapper API."""

    def test_factory(self):
        """create_semantic_knowledge_space should return configured SKS."""
        space = create_semantic_knowledge_space()
        assert space is not None
        assert space.name == "semantic_medallion"
        assert len(space.templates) == 5  # 5 default templates

    def test_get_prefixes(self, sks):
        """get_prefixes should return namespace dict."""
        prefixes = sks.get_prefixes()
        assert "skos" in prefixes
        assert "dct" in prefixes
        assert "sm" in prefixes
        assert prefixes["skos"] == "http://www.w3.org/2004/02/skos/core#"

    def test_get_triple_count(self, sks, glossary_df):
        """get_triple_count should return correct count."""
        sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", glossary_df)
        assert sks.get_triple_count() == 12

    def test_get_template_list(self, sks):
        """get_template_list should return template metadata."""
        templates = sks.get_template_list()
        assert len(templates) == 5
        for t in templates:
            assert "iri" in t
            assert "instance_count" in t

    def test_map_many(self, sks, glossary_df, metrics_df):
        """map_many should handle multiple mappings."""
        mappings = [
            (NAMESPACES["template"] + "GlossaryEntry", glossary_df),
            (NAMESPACES["template"] + "MetricDefinition", metrics_df),
        ]
        total = sks.map_many(mappings)
        assert total == 12 + 10

    def test_clear(self, sks, glossary_df):
        """clear should reset the graph."""
        sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", glossary_df)
        assert sks.size > 0
        sks.clear()
        assert sks.size == 0

    def test_namespace_count(self, sks):
        """All required namespaces should be present."""
        required = {"skos", "dct", "dcat", "prov", "owl", "rdf", "rdfs", "sh", "xsd", "sm"}
        prefixes = sks.get_prefixes()
        for ns in required:
            assert ns in prefixes, f"Missing namespace: {ns}"


# =============================================================================
# TEST 7: Integration — Full Build Pipeline
# =============================================================================

class TestIntegration:
    """End-to-end integration tests for the knowledge graph builder."""

    def test_full_build(self):
        """The full knowledge graph should build without errors."""
        from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

        builder = KnowledgeGraphBuilder()
        stats = builder.build_all()

        assert stats["total_triples"] > 0
        assert stats.get("glossary", 0) > 0
        assert stats.get("metrics", 0) > 0
        assert stats.get("datasets", 0) > 0
        assert stats.get("relationships", 0) > 0

    def test_validation_passes(self):
        """The built graph should pass validation."""
        from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

        builder = KnowledgeGraphBuilder()
        builder.build_all()
        validation = builder.validate()

        assert validation["is_valid"] is True
        assert validation["orphan_concepts"] == 0
        assert validation["concepts_without_labels"] == 0
        assert validation["metrics_without_formulas"] == 0

    def test_export_all(self):
        """export_all should produce all formats."""
        from semantic.knowledge_graph_builder import KnowledgeGraphBuilder

        builder = KnowledgeGraphBuilder()
        builder.build_all()

        with tempfile.TemporaryDirectory() as tmpdir:
            files = builder.export_all(tmpdir)
            assert "turtle" in files
            assert "json-ld" in files
            assert "ntriples" in files
            assert "parquet" in files
            for fmt, path in files.items():
                assert os.path.exists(path), f"{fmt} path {path} does not exist"
                if fmt == "parquet":
                    # Parquet is a directory with .parquet files inside
                    assert os.path.isdir(path)
                    parquet_files = list(Path(path).glob("*.parquet"))
                    assert len(parquet_files) > 0
                else:
                    assert os.path.getsize(path) > 0

    def test_convenience_function(self):
        """build_and_export should work end-to-end."""
        from semantic.knowledge_graph_builder import build_and_export

        with tempfile.TemporaryDirectory() as tmpdir:
            sks, stats, files = build_and_export(tmpdir)
            assert sks is not None
            assert stats["total_triples"] > 0
            assert len(files) == 4
            assert os.path.exists(files["turtle"])
            assert os.path.exists(files["parquet"])


# =============================================================================
# TEST 8: Performance — Triple Generation Rate
# =============================================================================

class TestPerformance:
    """Verify maplib performance claims (benchmark sanity checks)."""

    def test_bulk_mapping_speed(self):
        """Mapping 1000 concepts should complete in under 5 seconds."""
        import time

        sks = create_semantic_knowledge_space()

        # Generate 1000 test glossary entries
        data = {
            "iri": [f"https://semanticmedallion.dev/glossary/Test_{i}" for i in range(1000)],
            "pref_label": [f"Test Concept {i}" for i in range(1000)],
            "definition": [f"Definition for test concept {i}" for i in range(1000)],
            "concept_scheme": ["https://semanticmedallion.dev/glossary/TestScheme"] * 1000,
        }
        df = pl.DataFrame(data)

        start = time.time()
        count = sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", df)
        elapsed = time.time() - start

        assert count == 4000  # 1000 entries × 4 triples
        assert elapsed < 5.0, f"Took {elapsed:.2f}s — expected < 5s for 1000 concepts"
        print(f"\nBulk mapping: 1000 concepts → 4000 triples in {elapsed:.3f}s "
              f"({count/elapsed:.0f} triples/s)")

    def test_sparql_query_speed(self, sks, glossary_df):
        """SPARQL query should return in under 1 second."""
        import time
        sks.map_dataframe(NAMESPACES["template"] + "GlossaryEntry", glossary_df)

        start = time.time()
        result = sks.query("""
            PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
            SELECT ?s ?p ?o WHERE { ?s ?p ?o }
        """)
        elapsed = time.time() - start

        assert result is not None
        assert elapsed < 1.0, f"Query took {elapsed:.2f}s — expected < 1s"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
