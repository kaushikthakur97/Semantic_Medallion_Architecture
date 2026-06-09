"""
=============================================================================
TESTS — Bronze Layer Ingestion
=============================================================================

Tests for the FEMA API client, metadata ingestion, and data fetching.
Run with: pytest tests/test_bronze_ingestion.py -v
=============================================================================
"""

import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from unittest.mock import Mock, patch, MagicMock

from config.settings import config
from bronze.fema_api_client import FemaAPIClient


# ---------------------------------------------------------------------------
# FemaAPIClient Tests
# ---------------------------------------------------------------------------

class TestFemaAPIClient:
    """Tests for the generic FEMA API client."""

    def test_init_valid_dataset(self):
        """Test that client initializes for valid dataset keys."""
        client = FemaAPIClient("claims")
        assert client.dataset_key == "claims"
        assert client.batch_id is not None
        assert client.ingestion_ts is not None
        assert client.full_url == "https://www.fema.gov/api/open/v2/FimaNfipClaims"

    def test_init_invalid_dataset_raises(self):
        """Test that invalid dataset key raises ValueError."""
        with pytest.raises(ValueError):
            FemaAPIClient("nonexistent_dataset")

    def test_get_metadata_envelope(self):
        """Test metadata envelope generation with provenance fields."""
        client = FemaAPIClient("claims")
        envelope = client.get_metadata_envelope()

        assert "_ingestion_timestamp" in envelope
        assert "_batch_id" in envelope
        assert "_source_url" in envelope
        assert envelope["_source_system"] == "FEMA OpenFEMA API"
        assert envelope["_dataset_name"] == "claims"

    def test_hash_record_deterministic(self):
        """Test that record hashing is deterministic."""
        client = FemaAPIClient("claims")
        record = {"id": "test-1", "state": "FL", "amount": 5000}

        hash1 = client.hash_record(record)
        hash2 = client.hash_record(record)

        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex digest

    def test_hash_record_different_data(self):
        """Test that different records produce different hashes."""
        client = FemaAPIClient("claims")
        record1 = {"id": "test-1", "state": "FL"}
        record2 = {"id": "test-2", "state": "TX"}

        assert client.hash_record(record1) != client.hash_record(record2)

    def test_session_headers(self):
        """Test that session headers are correctly configured."""
        client = FemaAPIClient("claims")
        headers = client.session.headers

        assert "Accept" in headers
        assert headers["Accept"] == "application/json"
        assert "User-Agent" in headers
        assert "SemanticMedallion" in headers["User-Agent"]

    @patch("bronze.fema_api_client.requests.Session.get")
    def test_fetch_single_page_success(self, mock_get):
        """Test successful single-page fetch."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "FimaNfipClaims": [
                {"id": "test-1", "state": "FL"},
                {"id": "test-2", "state": "TX"},
            ]
        }
        mock_get.return_value = mock_response

        client = FemaAPIClient("claims")
        batch = client._fetch_with_retry({"$top": 1000, "$skip": 0})

        assert len(batch) == 2
        assert batch[0]["state"] == "FL"

    @patch("bronze.fema_api_client.requests.Session.get")
    def test_fetch_handles_list_response(self, mock_get):
        """Test that client handles array response format."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = [
            {"id": "test-1"}, {"id": "test-2"}
        ]
        mock_get.return_value = mock_response

        client = FemaAPIClient("claims")
        batch = client._fetch_with_retry({"$top": 1000, "$skip": 0})

        assert len(batch) == 2

    @patch("bronze.fema_api_client.requests.Session.get")
    def test_fetch_handles_empty_response(self, mock_get):
        """Test that client handles empty response gracefully."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {}
        mock_get.return_value = mock_response

        client = FemaAPIClient("claims")
        batch = client._fetch_with_retry({"$top": 1000, "$skip": 0})

        assert batch == []

    @patch("bronze.fema_api_client.requests.Session.get")
    def test_stream_batches_yields_correctly(self, mock_get):
        """Test that stream_batches yields records correctly."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = [
            {"id": "test-1"}, {"id": "test-2"}
        ]
        mock_get.return_value = mock_response

        client = FemaAPIClient("claims")
        batches = list(client.stream_batches())

        assert len(batches) == 1
        assert client.records_fetched == 2

    @patch("bronze.fema_api_client.requests.Session.get")
    def test_stream_batches_empty_response(self, mock_get):
        """Test that stream_batches handles empty first page."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = []
        mock_get.return_value = mock_response

        client = FemaAPIClient("claims")
        batches = list(client.stream_batches())

        assert len(batches) == 0

    def test_checkpoint_initial_value(self):
        """Test that checkpoint starts as None."""
        client = FemaAPIClient("claims")
        assert client.checkpoint is None


# ---------------------------------------------------------------------------
# Integration-style tests (local data, no API calls)
# ---------------------------------------------------------------------------

class TestBronzeMetadataEnvelope:
    """Test that metadata envelope fields are correctly structured."""

    def test_provenance_fields_present(self):
        """Verify all PROV-required fields are in the envelope."""
        client = FemaAPIClient("policies")
        envelope = client.get_metadata_envelope()

        # PROV fields
        assert "_ingestion_timestamp" in envelope  # prov:generatedAtTime
        assert "_batch_id" in envelope             # prov:wasGeneratedBy
        assert "_source_url" in envelope           # prov:wasDerivedFrom

    def test_batch_id_is_unique(self):
        """Test that each client instance gets a unique batch ID."""
        client1 = FemaAPIClient("claims")
        client2 = FemaAPIClient("policies")

        assert client1.batch_id != client2.batch_id

    def test_source_url_correct_for_each_dataset(self):
        """Test that source URLs match the expected FEMA endpoints."""
        urls = {
            "claims": "https://www.fema.gov/api/open/v2/FimaNfipClaims",
            "policies": "https://www.fema.gov/api/open/v2/FimaNfipPolicies",
            "multi_loss": "https://www.fema.gov/api/open/v1/NfipMultipleLossProperties",
            "communities": "https://www.fema.gov/api/open/v1/NfipCommunityStatusBook",
        }

        for key, expected_url in urls.items():
            client = FemaAPIClient(key)
            assert client.full_url == expected_url


# ---------------------------------------------------------------------------
# Run tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
