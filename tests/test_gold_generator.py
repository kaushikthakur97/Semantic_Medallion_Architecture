"""
=============================================================================
TESTS — Gold Table Auto-Generation from Semantic Layer
=============================================================================

Validates the architectural fix: Gold tables are auto-generated from the
semantic layer instead of being manually hardcoded.
=============================================================================
"""

import json
import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class TestGoldConfigGenerator:
    """Test the GoldConfigGenerator that bridges semantic layer → Gold tables."""

    def test_generator_initializes(self):
        """GoldConfigGenerator should initialize without errors."""
        from gold.gold_generator import GoldConfigGenerator
        gen = GoldConfigGenerator()
        assert gen is not None
        assert gen._gold_configs == {}
        assert not gen._generated

    def test_load_semantic_layer(self):
        """Should load metric formulas, relationships, and glossary from semantic layer."""
        from gold.gold_generator import GoldConfigGenerator
        gen = GoldConfigGenerator()
        gen.load_semantic_layer()

        assert len(gen._metric_formulas) > 0, "Should have metric formulas"
        assert len(gen._relationships) > 0, "Should have entity relationships"
        assert "loss ratio" in gen._metric_formulas, "Should have Loss Ratio metric"

    def test_generate_all_produces_10_tables(self):
        """Should auto-generate all 10 Gold table configs."""
        from gold.gold_generator import GoldConfigGenerator
        gen = GoldConfigGenerator()
        gen.load_semantic_layer()
        configs = gen.generate_all()

        assert len(configs) == 10, f"Expected 10 Gold tables, got {len(configs)}"

        # Verify key tables exist
        table_names = {c.table_name for c in configs}
        assert "gold_claim_summary" in table_names
        assert "gold_loss_ratio_analysis" in table_names
        assert "gold_risk_scoring" in table_names

    def test_each_config_has_dimensions_and_measures(self):
        """Every Gold table config must have dimensions and measures."""
        from gold.gold_generator import GoldConfigGenerator
        gen = GoldConfigGenerator()
        gen.load_semantic_layer()
        configs = gen.generate_all()

        for cfg in configs:
            assert len(cfg.dimensions) > 0, f"{cfg.table_name}: must have dimensions"
            assert len(cfg.measures) > 0, f"{cfg.table_name}: must have measures"
            assert len(cfg.source_tables) > 0, f"{cfg.table_name}: must have source tables"

    def test_generate_for_metric(self):
        """Should generate a Gold table on demand for a specific metric."""
        from gold.gold_generator import GoldConfigGenerator
        gen = GoldConfigGenerator()
        gen.load_semantic_layer()

        config = gen.generate_for_metric("Loss Ratio", dimensions=["state", "year"])
        assert config is not None
        assert "Loss Ratio" in config.title
        assert "state" in config.dimensions
        assert len(config.measures) > 0
        assert config.measures[0].aggregation.value == "RATIO"

    def test_unknown_metric_returns_none(self):
        """Should return None for a metric not in the semantic layer."""
        from gold.gold_generator import GoldConfigGenerator
        gen = GoldConfigGenerator()
        gen.load_semantic_layer()

        config = gen.generate_for_metric("NonexistentMetric123")
        assert config is None

    def test_config_to_sql_generates_valid_sql(self):
        """Generated SQL should contain standard SQL clauses."""
        from gold.gold_generator import GoldConfigGenerator
        gen = GoldConfigGenerator()
        gen.load_semantic_layer()
        configs = gen.generate_all()

        for cfg in configs:
            sql = cfg.to_sql()
            assert "SELECT" in sql.upper(), f"{cfg.table_name}: SQL must have SELECT"
            assert "FROM" in sql.upper(), f"{cfg.table_name}: SQL must have FROM"
            assert "GROUP BY" in sql.upper(), f"{cfg.table_name}: SQL must have GROUP BY"

    def test_config_to_pyspark_generates_valid_code(self):
        """Generated PySpark should have materialized_view decorator."""
        from gold.gold_generator import GoldConfigGenerator
        gen = GoldConfigGenerator()
        gen.load_semantic_layer()
        configs = gen.generate_all()

        for cfg in configs:
            code = cfg.to_pyspark_code()
            assert "@dp.materialized_view" in code, f"{cfg.table_name}: must have dp decorator"
            assert "def " in code, f"{cfg.table_name}: must have function definition"
            assert "groupBy" in code, f"{cfg.table_name}: must have groupBy"

    def test_export_pyspark_produces_complete_file(self):
        """Exported PySpark file should contain all tables."""
        from gold.gold_generator import GoldConfigGenerator
        gen = GoldConfigGenerator()
        gen.load_semantic_layer()
        gen.generate_all()

        code = gen.export_pyspark(None)  # Don't write to disk
        assert '"""' in code, "Must have module docstring"
        assert "HAS_DP" in code, "Must have DP availability check"
        assert "GOLD_PROPERTIES" in code, "Must have gold properties"
        for name in gen._gold_configs:
            assert name in code, f"Generated code must include {name}"

    def test_metric_dict_export(self):
        """Config to_metric_dict should be JSON-serializable."""
        from gold.gold_generator import GoldConfigGenerator
        gen = GoldConfigGenerator()
        gen.load_semantic_layer()
        configs = gen.generate_all()

        for cfg in configs:
            d = cfg.to_metric_dict()
            json_str = json.dumps(d)
            assert len(json_str) > 0
            assert d["table_name"] == cfg.table_name


class TestIRIMinter:
    """Test the centralized IRI minter."""

    def test_mint_metric_iri(self):
        from semantic.iri_minting import IRIMinter, EntityType
        minter = IRIMinter()
        iri = minter.mint(EntityType.METRIC, "Loss Ratio")
        assert "loss-ratio" in iri.full_iri
        assert iri.entity_type == EntityType.METRIC
        assert iri.curie.startswith("metric:")

    def test_mint_dataset_iri(self):
        from semantic.iri_minting import IRIMinter, EntityType
        minter = IRIMinter()
        iri = minter.mint(EntityType.DATASET, "gold_claim_summary")
        assert "gold-claim-summary" in iri.full_iri
        assert iri.entity_type == EntityType.DATASET

    def test_slugify(self):
        from semantic.iri_minting import slugify
        assert slugify("Loss Ratio") == "loss-ratio"
        assert slugify("gold_claim_summary") == "gold-claim-summary"
        assert slugify("ClaimsFrequency") == "claims-frequency"

    def test_iri_uniqueness(self):
        from semantic.iri_minting import IRIMinter, EntityType
        minter = IRIMinter()
        iri1 = minter.mint_metric("Loss Ratio")
        iri2 = minter.mint_metric("Loss Ratio")
        assert iri1.full_iri == iri2.full_iri, "Same name should produce same IRI"

    def test_bulk_minting(self):
        from semantic.iri_minting import IRIMinter, EntityType
        minter = IRIMinter()
        names = ["claim_summary", "flood_risk", "loss_ratio", "community_risk"]
        iris = minter.mint_batch(EntityType.DATASET, names)
        assert len(iris) == 4
        assert all(iri.entity_type == EntityType.DATASET for iri in iris)

    def test_curie_roundtrip(self):
        from semantic.iri_minting import IRIMinter, EntityType
        minter = IRIMinter()
        iri = minter.mint_metric("Loss Ratio")
        curie = iri.curie
        assert "metric:loss-ratio" == curie


class TestAgentGoldGenerationTools:
    """Test the new Gold generation agent tools."""

    def test_list_metrics_available(self):
        from ai_interface.gold_generation_tools import list_metrics_available
        result = list_metrics_available()
        data = json.loads(result)
        assert data["found"] is True
        assert data["count"] >= 10
        assert len(data["metrics"]) >= 10

    def test_list_silver_schemas(self):
        from ai_interface.gold_generation_tools import list_silver_schemas
        result = list_silver_schemas()
        data = json.loads(result)
        assert data["found"] is True
        assert "silver_claims" in data["schemas"]
        assert "silver_policies" in data["schemas"]

    def test_generate_gold_table_json(self):
        from ai_interface.gold_generation_tools import generate_gold_table
        result = generate_gold_table("Loss Ratio", dimensions="state,ratedFloodZone", output_format="json")
        data = json.loads(result)
        assert data["found"] is True
        assert data["config"]["table_name"] is not None

    def test_generate_gold_table_sql(self):
        from ai_interface.gold_generation_tools import generate_gold_table
        result = generate_gold_table("Loss Ratio", dimensions="state", output_format="sql")
        data = json.loads(result)
        assert data["found"] is True
        assert "SELECT" in data["sql"].upper()

    def test_generate_gold_table_pyspark(self):
        from ai_interface.gold_generation_tools import generate_gold_table
        result = generate_gold_table("Average Severity", dimensions="state,ratedFloodZone", output_format="pyspark")
        data = json.loads(result)
        assert data["found"] is True
        assert "@dp" in data["pyspark_code"]

    def test_find_gold_config(self):
        from ai_interface.gold_generation_tools import find_gold_config
        result = find_gold_config("gold_claim_summary")
        data = json.loads(result)
        assert data["found"] is True
        assert data["config"]["table_name"] == "gold_claim_summary"

    def test_deploy_dry_run(self):
        from ai_interface.gold_generation_tools import deploy_gold_table
        result = deploy_gold_table("gold_loss_ratio_analysis", mode="dry_run")
        data = json.loads(result)
        assert data["mode"] == "dry_run"
        assert data["validation"]["has_dimensions"] is True

    def test_unknown_metric_generation(self):
        from ai_interface.gold_generation_tools import generate_gold_table
        result = generate_gold_table("FakeMetricXYZ")
        data = json.loads(result)
        assert data["found"] is False


class TestVectorEmbeddings:
    """Test the vector embeddings pipeline."""

    def test_embedding_generator_initializes(self):
        from semantic.vector_embeddings import EmbeddingGenerator
        gen = EmbeddingGenerator()
        gen.initialize()
        assert gen.dimensions > 0
        assert gen.backend in ("sentence-transformers", "tfidf", "databricks", "openai")

    def test_embed_single_text(self):
        from semantic.vector_embeddings import EmbeddingGenerator
        import numpy as np
        gen = EmbeddingGenerator()
        gen.initialize()
        emb = gen.embed("What is a repetitive loss property?")
        assert isinstance(emb, np.ndarray)
        assert emb.shape == (gen.dimensions,)

    def test_embed_batch(self):
        from semantic.vector_embeddings import EmbeddingGenerator
        import numpy as np
        gen = EmbeddingGenerator()
        gen.initialize()
        texts = ["Loss ratio formula", "Flood zone classification", "CRS discount tiers"]
        embs = gen.embed(texts)
        assert embs.shape == (3, gen.dimensions)

    def test_vector_store_index_and_search(self):
        from semantic.vector_embeddings import (
            EmbeddingGenerator, VectorStore, EmbeddedChunk
        )
        gen = EmbeddingGenerator()
        gen.initialize()
        store = VectorStore(gen)

        # Create test chunks
        chunks = [
            EmbeddedChunk(
                chunk_id="test_1", doc_id="nfip_manual", doc_title="NFIP Manual",
                section="Flood Zones", chunk_text="VE zones are coastal high-hazard areas with velocity hazard.",
                topics=["flood zones"],
            ),
            EmbeddedChunk(
                chunk_id="test_2", doc_id="insurance_glossary", doc_title="Insurance Glossary",
                section="Loss Ratio", chunk_text="Loss Ratio is the ratio of incurred losses to earned premiums.",
                topics=["loss ratio", "glossary"],
            ),
            EmbeddedChunk(
                chunk_id="test_3", doc_id="crs_guide", doc_title="CRS Guide",
                section="CRS Discounts", chunk_text="CRS Class 1 provides 45% SFHA premium discount.",
                topics=["CRS", "discounts"],
            ),
        ]

        count = store.index_chunks(chunks)
        assert count == 3

        # Search
        results = store.search("coastal flood zones", top_k=2)
        assert len(results) > 0
        assert results[0].chunk.doc_title == "NFIP Manual"
        assert results[0].score >= 0

        # Topic-filtered search
        results = store.search("ratio", top_k=2, filter_topics=["loss ratio"])
        assert len(results) > 0
        assert any("Loss Ratio" in r.chunk.section for r in results)

    def test_search_with_context(self):
        from semantic.vector_embeddings import (
            EmbeddingGenerator, VectorStore, EmbeddedChunk
        )
        gen = EmbeddingGenerator()
        gen.initialize()
        store = VectorStore(gen)

        chunks = [
            EmbeddedChunk(
                chunk_id="ctx_1", doc_id="nfip_manual", doc_title="NFIP Manual",
                section="Claims", chunk_text="Claims should include building, contents, and ICC categories.",
                topics=["claims"],
            ),
        ]
        store.index_chunks(chunks)

        context = store.search_with_context("claims categories", top_k=1)
        assert "Claims" in context
        assert "building" in context
        assert "## Retrieved Business Documents" in context

    def test_empty_vector_store_search(self):
        from semantic.vector_embeddings import EmbeddingGenerator, VectorStore
        gen = EmbeddingGenerator()
        gen.initialize()
        store = VectorStore(gen)

        results = store.search("anything")
        assert results == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
