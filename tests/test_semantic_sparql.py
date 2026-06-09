"""
=============================================================================
TESTS — SPARQL Query Library
=============================================================================

Tests for the 30+ pre-built SPARQL queries and the dynamic query builder.
Verifies:
  1. All glossary queries return expected results
  2. All metric queries work with sample data
  3. Dataset catalog queries enumerate Gold tables
  4. Code resolution queries map values to meanings
  5. Relationship queries find join paths
  6. Integrity queries detect graph issues
  7. AI context queries produce usable output
  8. Dynamic query builders generate valid SPARQL
=============================================================================
"""

import sys
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from semantic.knowledge_graph_builder import KnowledgeGraphBuilder
from semantic.sparql_queries import (
    GLOSSARY_QUERIES,
    METRIC_QUERIES,
    DATASET_QUERIES,
    CODE_QUERIES,
    RELATIONSHIP_QUERIES,
    INTEGRITY_QUERIES,
    AI_CONTEXT_QUERIES,
    SPARQL_QUERIES,
    build_glossary_search,
    build_resolve_field,
    build_join_path,
)


@pytest.fixture(scope="module")
def builder():
    """Build a populated knowledge graph for testing."""
    b = KnowledgeGraphBuilder()
    b.build_all()
    return b


# =============================================================================
# GLOSSARY QUERIES
# =============================================================================

class TestGlossaryQueries:
    """Verify glossary lookup SPARQL queries."""

    def test_all_glossary(self, builder):
        result = builder.sks.query(GLOSSARY_QUERIES["all_glossary"])
        assert result is not None
        assert len(result) > 0, "Should have glossary entries"

    def test_find_glossary_by_label(self, builder):
        query = GLOSSARY_QUERIES["find_glossary_by_label"].format(term="Loss")
        result = builder.sks.query(query)
        assert result is not None
        assert len(result) > 0
        # Should find "Loss Ratio"
        labels = [str(row[1]) for row in result.iter_rows()]
        assert any("Loss" in l for l in labels)

    def test_glossary_label_exists(self, builder):
        query = GLOSSARY_QUERIES["glossary_label_exists"].format(label="Loss Ratio")
        result = builder.sks.ask(query)
        assert result is True

    def test_glossary_label_not_exists(self, builder):
        query = GLOSSARY_QUERIES["glossary_label_exists"].format(label="NonexistentTermXYZ")
        result = builder.sks.ask(query)
        assert result is False


# =============================================================================
# METRIC QUERIES
# =============================================================================

class TestMetricQueries:
    """Verify metric/KPI SPARQL queries."""

    def test_all_metrics(self, builder):
        result = builder.sks.query(METRIC_QUERIES["all_metrics"])
        assert result is not None
        assert len(result) >= 7, "Should have at least 7 standard metrics"

    def test_find_metric(self, builder):
        query = METRIC_QUERIES["find_metric"].format(term="Loss Ratio")
        result = builder.sks.query(query)
        assert result is not None
        assert len(result) > 0
        metrics = [str(row[1]) for row in result.iter_rows()]
        assert "Loss Ratio" in metrics

    def test_metrics_have_formulas(self, builder):
        result = builder.sks.query(METRIC_QUERIES["all_metrics"])
        for row in result.iter_rows():
            formula = str(row[3])
            assert len(formula) > 0, f"Metric {row[1]} has no formula"


# =============================================================================
# DATASET QUERIES
# =============================================================================

class TestDatasetQueries:
    """Verify DCAT dataset catalog queries."""

    def test_all_datasets(self, builder):
        result = builder.sks.query(DATASET_QUERIES["all_datasets"])
        assert result is not None
        assert len(result) == 10, "Should have all 10 Gold tables"

    def test_dataset_by_table(self, builder):
        query = DATASET_QUERIES["dataset_by_table"].format(
            table_name="gold_loss_ratio_analysis")
        result = builder.sks.query(query)
        assert result is not None
        assert len(result) == 1

    def test_dataset_count(self, builder):
        result = builder.sks.query(DATASET_QUERIES["dataset_count"])
        count = result.row(0)[0]
        assert count == 10


# =============================================================================
# CODE RESOLUTION QUERIES
# =============================================================================

class TestCodeQueries:
    """Verify code resolution SPARQL queries."""

    def test_all_codes(self, builder):
        """Should find code concepts if code mappings were loaded."""
        result = builder.sks.query(CODE_QUERIES["all_codes"])
        assert result is not None
        # With code mappings loaded, should have codes
        if len(result) > 0:
            for row in result.iter_rows():
                assert row[1] is not None  # notation
                assert row[2] is not None  # label


# =============================================================================
# RELATIONSHIP QUERIES
# =============================================================================

class TestRelationshipQueries:
    """Verify entity relationship / join path queries."""

    def test_all_relationships(self, builder):
        result = builder.sks.query(RELATIONSHIP_QUERIES["all_relationships"])
        assert result is not None
        assert len(result) >= 5, "Should have at least 5 entity relationships"

    def test_find_join_path(self, builder):
        query = RELATIONSHIP_QUERIES["find_join_path"].format(
            table_a="claim_summary", table_b="loss_ratio")
        result = builder.sks.query(query)
        assert result is not None
        assert len(result) > 0, "Should find join between claims and loss ratio"


# =============================================================================
# INTEGRITY QUERIES
# =============================================================================

class TestIntegrityQueries:
    """Verify graph integrity SPARQL queries."""

    def test_triple_count(self, builder):
        result = builder.sks.query(INTEGRITY_QUERIES["triple_count"])
        total = result.row(0)[0]
        assert total > 0, "Graph should have triples"

    def test_predicate_types(self, builder):
        result = builder.sks.query(INTEGRITY_QUERIES["predicate_types"])
        assert result is not None
        assert len(result) > 0

    def test_no_orphan_concepts(self, builder):
        result = builder.sks.query(INTEGRITY_QUERIES["orphan_concepts"])
        assert len(result) == 0, "No orphan concepts should exist"

    def test_no_metrics_without_formulas(self, builder):
        result = builder.sks.query(INTEGRITY_QUERIES["metrics_without_formulas"])
        assert len(result) == 0, "All metrics must have formulas"

    def test_graph_stats(self, builder):
        result = builder.sks.query(INTEGRITY_QUERIES["graph_stats"])
        subjects = result.row(0)[0]
        predicates = result.row(0)[1]
        objects = result.row(0)[2]
        triples = result.row(0)[3]
        assert triples >= subjects
        assert predicates > 0


# =============================================================================
# AI CONTEXT QUERIES
# =============================================================================

class TestAIContextQueries:
    """Verify AI context SPARQL queries."""

    def test_compact_context(self, builder):
        result = builder.sks.query(AI_CONTEXT_QUERIES["compact_context"])
        assert result is not None
        assert len(result) > 0

    def test_nl_to_sql_context(self, builder):
        result = builder.sks.query(AI_CONTEXT_QUERIES["nl_to_sql_context"])
        assert result is not None
        # Should contain business terms usable for NL→SQL

    def test_schema_context(self, builder):
        result = builder.sks.query(AI_CONTEXT_QUERIES["schema_context"])
        assert result is not None
        assert len(result) == 10, "Should have all 10 Gold tables"


# =============================================================================
# DYNAMIC QUERY BUILDERS
# =============================================================================

class TestQueryBuilders:
    """Verify dynamic SPARQL query builder functions."""

    def test_build_glossary_search(self):
        query = build_glossary_search("Loss", limit=5)
        assert "Loss" in query
        assert "LIMIT 5" in query
        assert "PREFIX skos:" in query

    def test_build_resolve_field(self):
        query = build_resolve_field("FLOOD_ZONE_MAPPING", "AE")
        assert "FLOOD_ZONE_MAPPING" in query
        assert '"AE"' in query

    def test_build_join_path(self):
        query = build_join_path("claims", "policies")
        assert "claims" in query
        assert "policies" in query
        assert "FILTER" in query

    def test_sparql_queries_catalog_complete(self):
        """All query categories should have entries."""
        assert len(GLOSSARY_QUERIES) >= 5
        assert len(METRIC_QUERIES) >= 3
        assert len(DATASET_QUERIES) >= 3
        assert len(CODE_QUERIES) >= 3
        assert len(RELATIONSHIP_QUERIES) >= 3
        assert len(INTEGRITY_QUERIES) >= 5
        assert len(AI_CONTEXT_QUERIES) >= 3
        assert len(SPARQL_QUERIES) >= 25


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
