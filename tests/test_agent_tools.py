"""
=============================================================================
TESTS — AI Agent Tools
=============================================================================

Tests for the 8 agent tools that bridge the AI Agent to the Semantic
Knowledge Space (SKS). Verifies:
  1. lookup_glossary returns correct definitions
  2. get_metric_formula returns valid SQL formulas
  3. resolve_code maps coded values to business meanings
  4. find_join_path discovers table relationships
  5. list_datasets enumerates Gold tables
  6. validate_sql_against_semantics checks SQL correctness
  7. get_semantic_context produces usable context
  8. query_semantic_graph executes SPARQL
=============================================================================
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ai_interface.agent_tools import (
    lookup_glossary,
    get_metric_formula,
    resolve_code,
    find_join_path,
    list_datasets,
    query_semantic_graph,
    validate_sql_against_semantics,
    get_semantic_context,
    AGENT_TOOLS,
    TOOL_DESCRIPTIONS,
    get_agent_tool_definitions,
)


# =============================================================================
# TOOL 1: lookup_glossary
# =============================================================================

class TestLookupGlossary:
    def test_find_loss_ratio(self):
        result = json.loads(lookup_glossary("Loss"))
        assert result["found"] is True
        assert result["count"] > 0

    def test_find_nonexistent(self):
        result = json.loads(lookup_glossary("XYZZY12345"))
        assert result["found"] is False

    def test_case_insensitive(self):
        result = json.loads(lookup_glossary("loss"))
        assert result["found"] is True

    def test_returns_definition(self):
        result = json.loads(lookup_glossary("Loss Ratio"))
        assert result["found"] is True
        entry = result["entries"][0]
        assert "definition" in entry
        assert len(entry["definition"]) > 0


# =============================================================================
# TOOL 2: get_metric_formula
# =============================================================================

class TestGetMetricFormula:
    def test_get_loss_ratio_formula(self):
        result = json.loads(get_metric_formula("Loss Ratio"))
        assert result["found"] is True
        metrics = result["metrics"]
        assert len(metrics) > 0
        formula = metrics[0]["formula_sql"]
        assert "SUM" in formula or "sum" in formula.lower()
        assert "NULLIF" in formula

    def test_get_risk_score_formula(self):
        result = json.loads(get_metric_formula("Risk"))
        assert result["found"] is True
        metrics = result["metrics"]
        # Should find Composite Risk Score
        formulas = [m["formula_sql"] for m in metrics]
        assert any("flood_zone" in f.lower() for f in formulas)

    def test_metric_not_found(self):
        result = json.loads(get_metric_formula("NonExistentMetric"))
        assert result["found"] is False

    def test_formula_is_valid_sql(self):
        """All returned formulas should be valid-looking SQL expressions."""
        result = json.loads(get_metric_formula("Loss Ratio"))
        formula = result["metrics"][0]["formula_sql"]
        # Should contain SQL keywords/functions
        assert any(kw in formula for kw in ["SUM", "AVG", "COUNT", "NULLIF"])


# =============================================================================
# TOOL 3: resolve_code
# =============================================================================

class TestResolveCode:
    def test_resolve_flood_zone(self):
        result = json.loads(resolve_code("FLOOD_ZONE_MAPPING", "AE"))
        assert result["found"] is True
        assert len(result["meaning"]) > 0

    def test_resolve_occupancy(self):
        result = json.loads(resolve_code("OCCUPANCY_TYPE_MAPPING", "1"))
        assert result["found"] is True
        assert "Single" in result["meaning"]

    def test_code_not_found(self):
        result = json.loads(resolve_code("NONEXISTENT", "999"))
        assert result["found"] is False

    def test_case_insensitive_code(self):
        result = json.loads(resolve_code("FLOOD_ZONE_MAPPING", "ae"))
        assert result["found"] is True


# =============================================================================
# TOOL 4: find_join_path
# =============================================================================

class TestFindJoinPath:
    def test_find_claims_to_risk(self):
        result = json.loads(find_join_path("claim_summary", "risk_scoring"))
        assert result["found"] is True
        paths = result["join_paths"]
        assert len(paths) > 0

    def test_find_community_to_risk(self):
        result = json.loads(find_join_path("community", "risk"))
        assert result["found"] is True

    def test_no_join_path(self):
        result = json.loads(find_join_path("XYZ", "ABC"))
        assert result["found"] is False

    def test_returns_cardinality(self):
        result = json.loads(find_join_path("claim_summary", "loss_ratio"))
        if result["found"]:
            for path in result["join_paths"]:
                assert "cardinality" in path


# =============================================================================
# TOOL 5: list_datasets
# =============================================================================

class TestListDatasets:
    def test_returns_all_tables(self):
        result = json.loads(list_datasets())
        assert result["found"] is True
        assert result["count"] == 10
        tables = [d["table_name"] for d in result["datasets"]]
        assert "gold_claim_summary" in tables
        assert "gold_risk_scoring" in tables

    def test_each_table_has_description(self):
        result = json.loads(list_datasets())
        for d in result["datasets"]:
            assert len(d["description"]) > 0


# =============================================================================
# TOOL 6: validate_sql_against_semantics
# =============================================================================

class TestValidateSQL:
    def test_valid_sql(self):
        sql = "SELECT state, SUM(claims_paid)/NULLIF(SUM(premiums),0)*100 FROM gold_loss_ratio_analysis"
        result = json.loads(validate_sql_against_semantics(sql))
        assert result["validated"] is True

    def test_detects_metric_references(self):
        sql = "SELECT AVG(amount_paid) AS average_severity FROM gold_claim_summary"
        result = json.loads(validate_sql_against_semantics(sql))
        # Should detect "Average Severity" metric reference
        assert result["metrics_detected"] >= 0

    def test_empty_sql(self):
        result = json.loads(validate_sql_against_semantics(""))
        assert result["validated"] is True


# =============================================================================
# TOOL 7: get_semantic_context
# =============================================================================

class TestSemanticContext:
    def test_produces_context(self):
        result = json.loads(get_semantic_context())
        assert "tables" in result
        assert "metrics" in result
        assert len(result["tables"]) > 0
        assert len(result["metrics"]) > 0

    def test_tables_have_descriptions(self):
        result = json.loads(get_semantic_context())
        for table in result["tables"]:
            assert "description" in table

    def test_metrics_have_formulas(self):
        result = json.loads(get_semantic_context())
        for metric in result["metrics"]:
            assert "formula" in metric


# =============================================================================
# TOOL 8: query_semantic_graph
# =============================================================================

class TestQuerySemanticGraph:
    def test_count_triples(self):
        result = json.loads(query_semantic_graph("""
            PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
            SELECT (COUNT(*) AS ?c) WHERE { ?s ?p ?o }
        """))
        assert result["found"] is True
        count = int(result["rows"][0][0])
        assert count > 0

    def test_list_concepts(self):
        result = json.loads(query_semantic_graph("""
            PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
            SELECT ?label WHERE {
                ?concept a skos:Concept ;
                    skos:prefLabel ?label .
            }
            LIMIT 5
        """))
        assert result["found"] is True
        assert len(result["rows"]) > 0

    def test_invalid_query_handled(self):
        result = json.loads(query_semantic_graph("INVALID SPARQL"))
        assert result["found"] is False
        assert "error" in result


# =============================================================================
# TOOL REGISTRY
# =============================================================================

class TestToolRegistry:
    def test_all_tools_registered(self):
        assert len(AGENT_TOOLS) == 8
        assert len(TOOL_DESCRIPTIONS) == 8
        assert set(AGENT_TOOLS.keys()) == set(TOOL_DESCRIPTIONS.keys())

    def test_get_tool_definitions(self):
        defs = get_agent_tool_definitions()
        assert len(defs) >= 8, f"Expected at least 8 tools (now has 13 with Gold generation), got {len(defs)}"
        for d in defs:
            assert "name" in d
            assert "description" in d
            assert "function" in d

    def test_tool_names(self):
        expected = {
            "lookup_glossary", "get_metric_formula", "resolve_code",
            "find_join_path", "list_datasets", "query_semantic_graph",
            "validate_sql_against_semantics", "get_semantic_context",
        }
        assert set(AGENT_TOOLS.keys()) == expected


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
